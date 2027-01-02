"""Tests for the command line entry point with the model and the loop replaced by fakes."""

from __future__ import annotations

import pytest
from langchain_core.runnables import RunnableLambda

from hdloop import __main__ as cli
from hdloop.graph import Attempt, LoopResult
from hdloop.schemas import SimulationResult, SynthesisResult
from hdloop.tools import ToolNotFoundError
from hdloop.verify import VerificationReport

FAILED = VerificationReport(
    simulation=SimulationResult(compiled=True, passed=False, log="TEST FAILED: cycle 3")
)
VERIFIED = VerificationReport(
    simulation=SimulationResult(compiled=True, passed=True, log="TEST PASSED"),
    synthesis=SynthesisResult(synthesized=True, luts=1, flip_flops=4),
)


@pytest.fixture
def fake_pipeline(monkeypatch, counter_spec):
    monkeypatch.setattr(cli, "build_chat_model", lambda settings: object())
    monkeypatch.setattr(cli, "build_spec_agent", lambda m: RunnableLambda(lambda _: counter_spec))
    monkeypatch.setattr(cli, "build_coder_agent", lambda m, version: object())


def make_result(spec, bundle, *reports):
    attempts = [
        Attempt(round=number, bundle=bundle, report=report)
        for number, report in enumerate(reports, start=1)
    ]
    return LoopResult(
        spec=spec,
        bundle=bundle,
        report=reports[-1],
        rounds=len(reports),
        attempts=attempts,
    )


def test_cli_prints_each_round_and_the_verdict(
    fake_pipeline, monkeypatch, capsys, counter_spec, good_bundle
):
    result = make_result(counter_spec, good_bundle, FAILED, VERIFIED)
    monkeypatch.setattr(cli, "run_loop", lambda *args, **kwargs: result)

    assert cli.main(["licznik"]) == 0

    out = capsys.readouterr().out
    assert "round 1: testbench failed" in out
    assert "round 2: verified" in out
    assert "VERIFIED in 2 round(s): 1 LUT, 4 FF." in out


def test_cli_exits_with_one_when_nothing_verified(
    fake_pipeline, monkeypatch, capsys, counter_spec, broken_bundle
):
    result = make_result(counter_spec, broken_bundle, FAILED)
    monkeypatch.setattr(cli, "run_loop", lambda *args, **kwargs: result)

    assert cli.main(["licznik"]) == 1

    assert "NOT VERIFIED" in capsys.readouterr().err


def test_cli_explains_a_missing_tool_instead_of_a_traceback(fake_pipeline, monkeypatch, capsys):
    def missing(*args, **kwargs):
        raise ToolNotFoundError("'iverilog' not found on PATH. See README for installation.")

    monkeypatch.setattr(cli, "run_loop", missing)

    assert cli.main(["licznik"]) == 2

    assert "iverilog" in capsys.readouterr().err


def test_cli_writes_the_files_when_asked(
    fake_pipeline, monkeypatch, tmp_path, counter_spec, good_bundle
):
    result = make_result(counter_spec, good_bundle, VERIFIED)
    monkeypatch.setattr(cli, "run_loop", lambda *args, **kwargs: result)

    cli.main(["licznik", "--out", str(tmp_path / "out")])

    assert (tmp_path / "out" / "design.v").read_text(encoding="utf-8") == good_bundle.design
    assert (tmp_path / "out" / "tb.v").read_text(encoding="utf-8") == good_bundle.testbench


def test_cli_writes_files_with_unix_line_endings(
    fake_pipeline, monkeypatch, tmp_path, counter_spec, good_bundle
):
    bundle = good_bundle.model_copy(update={"design": "module counter;\nendmodule\n"})
    result = make_result(counter_spec, bundle, VERIFIED)
    monkeypatch.setattr(cli, "run_loop", lambda *args, **kwargs: result)

    cli.main(["licznik", "--out", str(tmp_path)])

    assert b"\r" not in (tmp_path / "design.v").read_bytes()
