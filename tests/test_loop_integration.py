"""The loop with the real simulator and synthesizer; only the Coder is scripted."""

from __future__ import annotations

import shutil

import pytest

from hdloop.graph import run_loop
from hdloop.verify import verify_bundle
from helpers import ScriptedCoder

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        any(shutil.which(tool) is None for tool in ("iverilog", "vvp", "yosys")),
        reason="iverilog, vvp and yosys must be on PATH",
    ),
]


def test_verifier_accepts_the_correct_counter(counter_spec, good_bundle):
    report = verify_bundle(counter_spec, good_bundle)

    assert report.verified
    assert report.synthesis.flip_flops == 4


def test_verifier_rejects_the_broken_counter_with_a_readable_report(counter_spec, broken_bundle):
    report = verify_bundle(counter_spec, broken_bundle)

    assert not report.verified
    assert report.synthesis is None
    assert "TEST FAILED" in report.feedback()


def test_verifier_reports_a_compile_error(counter_spec, good_bundle):
    bundle = good_bundle.model_copy(update={"design": good_bundle.design.replace("endmodule", "")})

    report = verify_bundle(counter_spec, bundle)

    assert not report.verified
    assert "do not compile" in report.feedback()


def test_loop_repairs_a_broken_design(counter_spec, broken_bundle, good_bundle):
    coder = ScriptedCoder(broken_bundle, good_bundle)

    result = run_loop(counter_spec, coder.as_runnable(), max_rounds=3)

    assert result.verified
    assert result.rounds == 2
    assert "TEST FAILED" in coder.calls[1]["revision"]
