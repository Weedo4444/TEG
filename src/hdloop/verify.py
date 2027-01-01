"""Verifier: checks a `CodeBundle` with the simulator and the synthesizer.

This is plain code, not an LLM. Its verdict is what the loop trusts, and its report is the
feedback the Coder reads on the next round.
"""

from __future__ import annotations

import re

from pydantic import BaseModel, Field

from hdloop.schemas import CodeBundle, HdlSpec, SimulationResult, SynthesisResult
from hdloop.tools import run_simulation, run_synthesis
from hdloop.tools.hdl import FAIL_MARKER, PASS_MARKER

TESTBENCH_TOP = "tb"


class VerificationReport(BaseModel):
    """What the verifier found. `verified` is true only if every stage succeeded."""

    problems: list[str] = Field(default_factory=list, description="Structural problems found.")
    simulation: SimulationResult | None = None
    synthesis: SynthesisResult | None = None

    @property
    def verified(self) -> bool:
        return (
            not self.problems
            and self.simulation is not None
            and self.simulation.passed
            and self.synthesis is not None
            and self.synthesis.synthesized
        )

    def summary(self) -> str:
        """One short line saying where the attempt stopped."""
        if self.problems:
            return f"structural problem: {self.problems[0]}"
        sim = self.simulation
        if sim is None:
            return "not verified"
        if not sim.compiled:
            return "does not compile"
        if sim.timed_out:
            return "simulation timed out"
        if not sim.passed:
            return "testbench failed"
        if self.synthesis is None or not self.synthesis.synthesized:
            return "simulation passed, synthesis failed"
        return "verified"

    def feedback(self) -> str:
        """A message for the Coder that explains the first thing that went wrong."""
        if self.problems:
            return "Structural problems (fix these first):\n" + "\n".join(
                f"- {problem}" for problem in self.problems
            )
        sim = self.simulation
        if sim is None:
            return "Verification did not run."
        if not sim.compiled:
            return f"The design and testbench do not compile (iverilog):\n{sim.errors}"
        if sim.timed_out:
            return f"The simulation timed out. {sim.errors}"
        if not sim.passed:
            return (
                "The simulation ran but the testbench did not pass. Decide from the "
                f"specification whether the design or the testbench is wrong.\n"
                f"Simulation output:\n{sim.log}\n{sim.errors}".rstrip()
            )
        synth = self.synthesis
        if synth is None or not synth.synthesized:
            errors = synth.errors if synth else ""
            return f"The simulation passed but synthesis for Artix-7 (yosys) failed:\n{errors}"
        return "Verified."


def check_bundle(spec: HdlSpec, bundle: CodeBundle) -> list[str]:
    """Cheap structural checks that give clearer messages than a compiler error would."""
    name = re.escape(spec.module_name)
    problems = []

    if not re.search(rf"\bmodule\s+{name}\b", bundle.design):
        problems.append(f"The design does not define a module named {spec.module_name!r}.")
    if re.search(rf"\bmodule\s+{TESTBENCH_TOP}\b", bundle.design):
        problems.append(f"The design must not define a module named {TESTBENCH_TOP!r}.")
    for port in spec.ports:
        if not re.search(rf"\b{re.escape(port.name)}\b", bundle.design):
            problems.append(f"Port {port.name!r} from the specification is missing in the design.")

    if not re.search(rf"\bmodule\s+{TESTBENCH_TOP}\b", bundle.testbench):
        problems.append(f"The testbench module must be named {TESTBENCH_TOP!r}.")
    if "$finish" not in bundle.testbench:
        problems.append("The testbench never calls $finish.")
    for marker in (PASS_MARKER, FAIL_MARKER):
        if marker not in bundle.testbench:
            problems.append(f"The testbench never prints {marker!r}.")
    return problems


def verify_bundle(spec: HdlSpec, bundle: CodeBundle) -> VerificationReport:
    """Run structural checks, then the simulation, then synthesis. Stop at the first failure."""
    problems = check_bundle(spec, bundle)
    if problems:
        return VerificationReport(problems=problems)

    simulation = run_simulation(bundle.design, bundle.testbench, top=TESTBENCH_TOP)
    if not simulation.passed:
        return VerificationReport(simulation=simulation)

    synthesis = run_synthesis(bundle.design, top=spec.module_name)
    return VerificationReport(simulation=simulation, synthesis=synthesis)
