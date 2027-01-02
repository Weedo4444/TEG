"""Tests for the Coder <-> verifier loop. Coder and verifier are fakes: no API, no simulator."""

from __future__ import annotations

import pytest

from hdloop.graph import run_loop
from hdloop.schemas import SimulationResult, SynthesisResult
from hdloop.verify import VerificationReport
from helpers import ScriptedCoder

GOOD = VerificationReport(
    simulation=SimulationResult(compiled=True, passed=True, log="TEST PASSED"),
    synthesis=SynthesisResult(synthesized=True, luts=0, flip_flops=4),
)
BAD = VerificationReport(
    simulation=SimulationResult(compiled=True, passed=False, log="TEST FAILED: cycle 1")
)


def scripted_verifier(*reports):
    seen = []

    def verifier(spec, bundle):
        seen.append(bundle)
        return reports[len(seen) - 1]

    verifier.seen = seen
    return verifier


def test_stops_after_the_first_round_when_verified(counter_spec, good_bundle):
    coder = ScriptedCoder(good_bundle)

    result = run_loop(
        counter_spec, coder.as_runnable(), max_rounds=4, verifier=scripted_verifier(GOOD)
    )

    assert result.verified
    assert result.rounds == 1
    assert len(coder.calls) == 1
    assert "Write the design" in coder.calls[0]["revision"]


def test_feeds_the_failure_back_and_stops_when_the_retry_succeeds(
    counter_spec, broken_bundle, good_bundle
):
    coder = ScriptedCoder(broken_bundle, good_bundle)

    result = run_loop(
        counter_spec, coder.as_runnable(), max_rounds=4, verifier=scripted_verifier(BAD, GOOD)
    )

    assert result.verified
    assert result.rounds == 2
    assert result.bundle == good_bundle
    second_request = coder.calls[1]["revision"]
    assert broken_bundle.design in second_request
    assert "TEST FAILED: cycle 1" in second_request
    assert [attempt.report.verified for attempt in result.attempts] == [False, True]


def test_gives_up_after_max_rounds(counter_spec, broken_bundle):
    coder = ScriptedCoder(broken_bundle, broken_bundle, broken_bundle)

    result = run_loop(
        counter_spec,
        coder.as_runnable(),
        max_rounds=3,
        verifier=scripted_verifier(BAD, BAD, BAD),
    )

    assert not result.verified
    assert result.rounds == 3
    assert len(coder.calls) == 3
    assert len(result.attempts) == 3


def test_max_rounds_of_one_means_a_single_attempt(counter_spec, broken_bundle):
    coder = ScriptedCoder(broken_bundle)

    result = run_loop(
        counter_spec, coder.as_runnable(), max_rounds=1, verifier=scripted_verifier(BAD)
    )

    assert not result.verified
    assert result.rounds == 1


def test_rejects_a_non_positive_max_rounds(counter_spec, good_bundle):
    with pytest.raises(ValueError, match="max_rounds"):
        run_loop(counter_spec, ScriptedCoder(good_bundle).as_runnable(), max_rounds=0)
