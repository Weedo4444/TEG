"""Run iverilog/vvp (simulation) and yosys (synthesis) on Verilog given as strings.

The functions never raise on a bad design: compiler errors, failing testbenches and timeouts
come back as data, so that an agent can read them and fix the code. They raise only when a
tool is missing or an argument is unsafe, because those are bugs in the caller.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from hdloop.schemas import SimulationResult, SynthesisResult

PASS_MARKER = "TEST PASSED"
FAIL_MARKER = "TEST FAILED"
MAX_OUTPUT_CHARS = 4000
DEFAULT_SIM_TIMEOUT_S = 30
DEFAULT_SYNTH_TIMEOUT_S = 60

_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_LUT_CELL = re.compile(r"LUT\d")
_FLIP_FLOP_CELL = re.compile(r"FD[A-Z]*")


class ToolNotFoundError(RuntimeError):
    """A required command-line tool is not on PATH."""


def _require(tool: str) -> str:
    path = shutil.which(tool)
    if path is None:
        raise ToolNotFoundError(f"{tool!r} not found on PATH. See README for installation.")
    return path


def _run(command: list[str], cwd: Path, timeout_s: float) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - command is a list, never a shell string
        command,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout_s,
        check=False,
    )


def _truncate(text: str, limit: int = MAX_OUTPUT_CHARS) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n... [truncated {len(text) - limit} characters]"


def run_simulation(
    design: str,
    testbench: str,
    *,
    top: str = "tb",
    timeout_s: float = DEFAULT_SIM_TIMEOUT_S,
) -> SimulationResult:
    """Compile `design` with `testbench` and simulate it.

    A run passes only if the simulation exits cleanly, prints PASS_MARKER and never prints
    FAIL_MARKER. A testbench that prints neither does not pass, so a testbench that checks
    nothing cannot produce a false success.
    """
    _validate_identifier(top)
    iverilog = _require("iverilog")
    vvp = _require("vvp")

    with tempfile.TemporaryDirectory(prefix="hdloop-") as tmp:
        workdir = Path(tmp)
        (workdir / "design.v").write_text(design, encoding="utf-8")
        (workdir / "tb.v").write_text(testbench, encoding="utf-8")

        try:
            compiled = _run(
                [iverilog, "-g2012", "-s", top, "-o", "sim.vvp", "design.v", "tb.v"],
                workdir,
                timeout_s,
            )
        except subprocess.TimeoutExpired:
            return SimulationResult(
                compiled=False, passed=False, timed_out=True, errors="Compilation timed out."
            )
        if compiled.returncode != 0:
            return SimulationResult(
                compiled=False,
                passed=False,
                errors=_truncate(compiled.stderr or compiled.stdout),
            )

        try:
            ran = _run([vvp, "sim.vvp"], workdir, timeout_s)
        except subprocess.TimeoutExpired:
            return SimulationResult(
                compiled=True,
                passed=False,
                timed_out=True,
                errors=(
                    f"Simulation did not finish in {timeout_s} s. Does the testbench call $finish?"
                ),
            )

    passed = ran.returncode == 0 and PASS_MARKER in ran.stdout and FAIL_MARKER not in ran.stdout
    return SimulationResult(
        compiled=True,
        passed=passed,
        log=_truncate(ran.stdout),
        errors=_truncate(ran.stderr),
    )


def run_synthesis(
    design: str,
    *,
    top: str,
    timeout_s: float = DEFAULT_SYNTH_TIMEOUT_S,
) -> SynthesisResult:
    """Synthesize `design` for Xilinx 7-series with yosys and report resource use."""
    _validate_identifier(top)  # `top` goes into a yosys script, so it must be a plain name
    yosys = _require("yosys")

    with tempfile.TemporaryDirectory(prefix="hdloop-") as tmp:
        workdir = Path(tmp)
        (workdir / "design.v").write_text(design, encoding="utf-8")
        script = (
            f"read_verilog -sv design.v; synth_xilinx -top {top} -flatten; "
            "tee -o stats.json stat -json"
        )
        try:
            proc = _run([yosys, "-q", "-p", script], workdir, timeout_s)
        except subprocess.TimeoutExpired:
            return SynthesisResult(
                synthesized=False, timed_out=True, errors=f"yosys did not finish in {timeout_s} s."
            )
        if proc.returncode != 0:
            return SynthesisResult(synthesized=False, errors=_truncate(proc.stderr or proc.stdout))

        cells = parse_cell_counts((workdir / "stats.json").read_text(encoding="utf-8"))

    luts, flip_flops = count_resources(cells)
    return SynthesisResult(synthesized=True, luts=luts, flip_flops=flip_flops, cells=cells)


def parse_cell_counts(stats_json: str) -> dict[str, int]:
    """Read cell counts by type from the output of yosys `stat -json`."""
    data = json.loads(stats_json)
    by_type = data.get("design", {}).get("num_cells_by_type")
    if by_type is None:  # older yosys reports only per module
        by_type = {}
        for module in data.get("modules", {}).values():
            for name, count in module.get("num_cells_by_type", {}).items():
                by_type[name] = by_type.get(name, 0) + count
    return {name: int(count) for name, count in by_type.items()}


def count_resources(cells: dict[str, int]) -> tuple[int, int]:
    """Return (LUTs, flip-flops) from cell counts by type."""
    luts = sum(n for name, n in cells.items() if _LUT_CELL.fullmatch(name))
    flip_flops = sum(n for name, n in cells.items() if _FLIP_FLOP_CELL.fullmatch(name))
    return luts, flip_flops


def _validate_identifier(name: str) -> None:
    if not _IDENTIFIER.fullmatch(name):
        raise ValueError(f"{name!r} is not a plain Verilog module name")
