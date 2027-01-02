"""Unit tests for the HDL tool wrappers. No external tools are needed: subprocess is faked."""

from __future__ import annotations

import json
import subprocess

import pytest

from hdloop.tools import hdl


def proc(
    returncode: int = 0, stdout: str = "", stderr: str = ""
) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


@pytest.fixture
def fake_run(monkeypatch):
    """Replace the tool lookup and the subprocess call; feed results from a list."""

    def install(*results):
        queue = list(results)

        def _fake(command, cwd, timeout_s):
            result = queue.pop(0)
            if isinstance(result, Exception):
                raise result
            return result

        monkeypatch.setattr(hdl, "_require", lambda tool: tool)
        monkeypatch.setattr(hdl, "_run", _fake)

    return install


def test_compile_error_is_reported_as_data(fake_run):
    fake_run(proc(returncode=1, stderr="design.v:2: syntax error"))

    result = hdl.run_simulation("module x;", "module tb;")

    assert not result.compiled
    assert not result.passed
    assert "syntax error" in result.errors


def test_simulation_passes_only_with_pass_marker(fake_run):
    fake_run(proc(), proc(stdout="cycle 1\nTEST PASSED\n"))

    result = hdl.run_simulation("d", "t")

    assert result.compiled
    assert result.passed


def test_fail_marker_beats_pass_marker(fake_run):
    fake_run(proc(), proc(stdout="TEST FAILED: cycle 3\nTEST PASSED\n"))

    assert not hdl.run_simulation("d", "t").passed


def test_testbench_without_any_marker_does_not_pass(fake_run):
    fake_run(proc(), proc(stdout="q=1\nq=2\n"))

    result = hdl.run_simulation("d", "t")

    assert result.compiled
    assert not result.passed


def test_simulation_timeout_is_reported(fake_run):
    fake_run(proc(), subprocess.TimeoutExpired(cmd="vvp", timeout=1))

    result = hdl.run_simulation("d", "t", timeout_s=1)

    assert result.compiled
    assert result.timed_out
    assert not result.passed


def test_missing_tool_raises(monkeypatch):
    monkeypatch.setattr(hdl.shutil, "which", lambda tool: None)

    with pytest.raises(hdl.ToolNotFoundError, match="iverilog"):
        hdl.run_simulation("d", "t")


@pytest.mark.parametrize("top", ["a; shell rm -rf x", "1abc", "", "a b", "a-b"])
def test_synthesis_rejects_unsafe_module_names(top):
    with pytest.raises(ValueError):
        hdl.run_synthesis("module x; endmodule", top=top)


def test_parse_cell_counts_prefers_design_section():
    stats = json.dumps(
        {
            "modules": {"\\top": {"num_cells_by_type": {"FDRE": 99}}},
            "design": {"num_cells_by_type": {"FDRE": 4, "LUT2": 3}},
        }
    )

    assert hdl.parse_cell_counts(stats) == {"FDRE": 4, "LUT2": 3}


def test_parse_cell_counts_sums_modules_when_no_design_section():
    stats = json.dumps(
        {
            "modules": {
                "\\a": {"num_cells_by_type": {"FDRE": 1, "LUT1": 2}},
                "\\b": {"num_cells_by_type": {"FDRE": 2}},
            }
        }
    )

    assert hdl.parse_cell_counts(stats) == {"FDRE": 3, "LUT1": 2}


def test_count_resources_groups_luts_and_flip_flops():
    cells = {"LUT1": 1, "LUT4": 2, "FDRE": 3, "FDCE": 1, "BUFG": 1, "CARRY4": 1}

    assert hdl.count_resources(cells) == (3, 4)


def test_long_output_is_truncated():
    text = "x" * (hdl.MAX_OUTPUT_CHARS + 50)

    truncated = hdl._truncate(text)

    assert len(truncated) < len(text)
    assert "truncated 50 characters" in truncated


def test_tools_never_read_from_the_console(monkeypatch, tmp_path):
    seen = {}

    def fake_subprocess_run(command, **kwargs):
        seen.update(kwargs)
        return proc()

    monkeypatch.setattr(subprocess, "run", fake_subprocess_run)

    hdl._run(["tool"], tmp_path, 5)

    assert seen["stdin"] is subprocess.DEVNULL
    assert seen["timeout"] == 5
