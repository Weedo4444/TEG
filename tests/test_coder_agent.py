"""Tests for the Coder agent and the verifier's structural checks. No API calls."""

from __future__ import annotations

import pytest
from langchain_core.runnables import RunnableLambda
from pydantic import ValidationError

from hdloop.agents.coder import (
    CODER_PROMPT,
    CODER_SYSTEM_PROMPT,
    build_coder_agent,
    format_revision,
    write_code,
)
from hdloop.schemas import CodeBundle
from hdloop.verify import VerificationReport, check_bundle


def test_code_bundle_rejects_blank_sources():
    with pytest.raises(ValidationError, match="empty"):
        CodeBundle(design="  ", testbench="module tb; endmodule")


def test_prompt_shows_the_spec_and_the_revision_text():
    system, human = CODER_PROMPT.invoke({"spec": "{SPEC}", "revision": "REVISE ME"}).to_messages()

    assert "{SPEC}" in human.content
    assert "REVISE ME" in human.content
    assert system.content == CODER_SYSTEM_PROMPT


def test_system_prompt_states_the_testbench_contract():
    for phrase in ("TEST PASSED", "TEST FAILED", "$finish", "named tb", "!=="):
        assert phrase in CODER_SYSTEM_PROMPT


def test_first_attempt_has_no_previous_code(counter_spec):
    assert "previous" not in format_revision(None, "").lower()


def test_revision_contains_previous_code_and_the_report(good_bundle):
    text = format_revision(good_bundle, "q is wrong at cycle 3")

    assert good_bundle.design in text
    assert good_bundle.testbench in text
    assert "q is wrong at cycle 3" in text


def test_agent_asks_the_model_for_the_code_bundle_schema(counter_spec, good_bundle):
    class FakeModel:
        schema = None

        def with_structured_output(self, schema):
            self.schema = schema
            return RunnableLambda(lambda _prompt_value: good_bundle)

    model = FakeModel()

    bundle = write_code(counter_spec, build_coder_agent(model))

    assert model.schema is CodeBundle
    assert bundle == good_bundle


def test_write_code_sends_the_spec_json_and_the_feedback(counter_spec, good_bundle):
    seen = {}

    def fake(inputs):
        seen.update(inputs)
        return good_bundle

    write_code(counter_spec, RunnableLambda(fake), previous=good_bundle, feedback="FIX THIS")

    assert '"module_name": "counter"' in seen["spec"]
    assert "FIX THIS" in seen["revision"]


def test_check_bundle_accepts_a_correct_bundle(counter_spec, good_bundle):
    assert check_bundle(counter_spec, good_bundle) == []


def test_check_bundle_reports_a_wrong_module_name(counter_spec, good_bundle):
    bundle = good_bundle.model_copy(update={"design": good_bundle.design.replace("counter", "cnt")})

    problems = check_bundle(counter_spec, bundle)

    assert any("'counter'" in problem for problem in problems)


def test_check_bundle_reports_a_missing_port(counter_spec, good_bundle):
    bundle = good_bundle.model_copy(update={"design": good_bundle.design.replace("rst", "reset")})

    assert any("'rst'" in problem for problem in check_bundle(counter_spec, bundle))


def test_check_bundle_reports_a_testbench_that_cannot_finish_or_report(counter_spec, good_bundle):
    bundle = good_bundle.model_copy(
        update={"testbench": 'module tb; initial $display("hi"); endmodule'}
    )

    problems = " ".join(check_bundle(counter_spec, bundle))

    assert "$finish" in problems
    assert "TEST PASSED" in problems
    assert "TEST FAILED" in problems


def test_check_bundle_reports_a_testbench_with_the_wrong_name(counter_spec, good_bundle):
    bundle = good_bundle.model_copy(
        update={"testbench": good_bundle.testbench.replace("module tb;", "module bench;")}
    )

    assert any("named 'tb'" in problem for problem in check_bundle(counter_spec, bundle))


def test_feedback_names_the_first_failure():
    report = VerificationReport(problems=["The testbench never calls $finish."])

    assert "fix these first" in report.feedback()
    assert not report.verified


def test_summary_says_where_the_attempt_stopped():
    assert "structural" in VerificationReport(problems=["x"]).summary()
    assert VerificationReport().summary() == "not verified"


def test_prompt_v2_extends_v1_with_a_testbench_pattern():
    from hdloop.agents.coder import CODER_SYSTEM_PROMPT_V1, CODER_SYSTEM_PROMPT_V2

    assert CODER_SYSTEM_PROMPT_V2.startswith(CODER_SYSTEM_PROMPT_V1)
    assert "behavioural model" in CODER_SYSTEM_PROMPT_V2
    assert "negedge" in CODER_SYSTEM_PROMPT_V2
    assert "behavioural model" not in CODER_SYSTEM_PROMPT_V1


def test_prompt_has_no_braces_that_the_template_would_read_as_variables():
    from hdloop.agents.coder import PROMPT_VERSIONS, make_prompt

    for version in PROMPT_VERSIONS:
        system, human = make_prompt(version).invoke({"spec": "S", "revision": "R"}).to_messages()
        assert system.content == PROMPT_VERSIONS[version]
        assert "S" in human.content


def test_unknown_prompt_version_is_rejected():
    from hdloop.agents.coder import make_prompt

    with pytest.raises(ValueError, match="v9"):
        make_prompt("v9")


def test_the_example_module_is_not_an_evaluation_task():
    from hdloop.agents.coder import CODER_SYSTEM_PROMPT_V2
    from hdloop.evaluation import load_tasks

    assert "toggle_en" in CODER_SYSTEM_PROMPT_V2
    assert all(task.module_name != "toggle_en" for task in load_tasks())
