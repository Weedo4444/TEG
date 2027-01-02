"""Tests for the Spec agent and its schema. The model is replaced by a fake: no API calls."""

from __future__ import annotations

import pytest
from langchain_core.runnables import RunnableLambda
from pydantic import ValidationError

from hdloop import __main__ as cli
from hdloop.agents import spec as spec_module
from hdloop.agents.spec import SPEC_PROMPT, build_spec_agent, write_spec
from hdloop.schemas import HdlSpec, Port

CLK = {"name": "clk", "direction": "input", "width": 1, "description": "clock"}
Q = {"name": "q", "direction": "output", "width": 4, "description": "count"}


def make_spec(**overrides) -> HdlSpec:
    fields = {
        "module_name": "counter",
        "summary": "A 4-bit counter.",
        "ports": [CLK, Q],
        "behavior": "q increases by one on every rising edge of clk and wraps from 15 to 0.",
        "test_scenarios": ["q wraps from 15 to 0"],
    }
    fields.update(overrides)
    return HdlSpec(**fields)


@pytest.mark.parametrize("name", ["", "1abc", "a b", "a-b", "zegar\u0142"])
def test_port_rejects_names_that_are_not_identifiers(name):
    with pytest.raises(ValidationError):
        Port(name=name, direction="input", width=1, description="x")


@pytest.mark.parametrize("width", [0, -3])
def test_port_rejects_non_positive_width(width):
    with pytest.raises(ValidationError):
        Port(name="a", direction="input", width=width, description="x")


def test_spec_rejects_duplicate_port_names():
    with pytest.raises(ValidationError, match="unique"):
        make_spec(ports=[CLK, Q, {**Q, "width": 8}])


def test_spec_needs_an_output_port():
    with pytest.raises(ValidationError, match="output"):
        make_spec(ports=[CLK])


def test_spec_needs_a_test_scenario():
    with pytest.raises(ValidationError, match="scenario"):
        make_spec(test_scenarios=[])


def test_spec_rejects_bad_module_name():
    with pytest.raises(ValidationError):
        make_spec(module_name="my counter")


def test_valid_spec_round_trips_through_json():
    spec = make_spec()

    assert HdlSpec.model_validate_json(spec.model_dump_json()) == spec


def test_prompt_passes_the_description_unchanged_as_the_human_message():
    system, human = SPEC_PROMPT.invoke({"description": "licznik do 9"}).to_messages()

    assert human.content == "licznik do 9"
    assert "Verilog" in system.content
    assert "English" in system.content


def test_agent_asks_the_model_for_the_hdl_spec_schema():
    class FakeModel:
        schema = None

        def with_structured_output(self, schema):
            self.schema = schema
            return RunnableLambda(lambda _prompt_value: make_spec())

    model = FakeModel()

    spec = write_spec("licznik", build_spec_agent(model))

    assert model.schema is HdlSpec
    assert spec.module_name == "counter"


def test_write_spec_rejects_a_blank_description():
    agent = RunnableLambda(lambda _: make_spec())

    with pytest.raises(ValueError, match="empty"):
        write_spec("   ", agent)


def test_cli_prints_the_spec_as_json(monkeypatch, capsys):
    monkeypatch.setattr(cli, "build_chat_model", lambda settings: object())
    monkeypatch.setattr(
        cli, "build_spec_agent", lambda model: RunnableLambda(lambda _: make_spec())
    )

    assert cli.main(["licznik 4-bitowy", "--spec-only"]) == 0

    assert '"module_name": "counter"' in capsys.readouterr().out


def test_spec_module_exports_prompt_text():
    assert "snake_case" in spec_module.SPEC_SYSTEM_PROMPT


def test_spec_prompt_tells_the_model_to_keep_names_from_the_request():
    assert "use exactly those names" in spec_module.SPEC_SYSTEM_PROMPT
