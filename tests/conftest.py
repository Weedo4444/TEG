"""Shared test helpers."""

from __future__ import annotations

from pathlib import Path

import pytest

from hdloop.schemas import CodeBundle, HdlSpec

DATA = Path(__file__).parent / "data"


def read_data(name: str) -> str:
    return (DATA / name).read_text(encoding="utf-8")


@pytest.fixture
def counter_spec() -> HdlSpec:
    """Specification that matches tests/data/counter*.v."""
    return HdlSpec(
        module_name="counter",
        summary="A 4-bit counter with synchronous reset.",
        ports=[
            {"name": "clk", "direction": "input", "width": 1, "description": "clock"},
            {"name": "rst", "direction": "input", "width": 1, "description": "reset"},
            {"name": "q", "direction": "output", "width": 4, "description": "count"},
        ],
        behavior="q counts up by one per rising edge of clk, wraps from 15 to 0, rst clears it.",
        test_scenarios=["q is 0 after reset", "q wraps from 15 to 0"],
    )


@pytest.fixture
def good_bundle() -> CodeBundle:
    return CodeBundle(design=read_data("counter.v"), testbench=read_data("counter_tb.v"))


@pytest.fixture
def broken_bundle() -> CodeBundle:
    """Counts by two: the testbench must catch it."""
    return CodeBundle(design=read_data("counter_broken.v"), testbench=read_data("counter_tb.v"))
