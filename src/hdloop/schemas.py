"""Data that crosses the boundary between the verification tools and the agents."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def is_identifier(name: str) -> bool:
    """True if `name` is a plain Verilog identifier (ASCII letters, digits, underscore)."""
    return _IDENTIFIER.fullmatch(name) is not None


class SimulationResult(BaseModel):
    """Outcome of compiling and simulating a design against a testbench."""

    compiled: bool = Field(description="True if iverilog accepted the design and the testbench.")
    passed: bool = Field(description="True only if the testbench printed the pass marker.")
    timed_out: bool = Field(default=False, description="True if a step hit the time limit.")
    log: str = Field(default="", description="Simulation stdout, truncated.")
    errors: str = Field(default="", description="Compiler or runtime errors, truncated.")


class SynthesisResult(BaseModel):
    """Outcome of synthesizing a design for Xilinx 7-series (Artix-7) with yosys."""

    synthesized: bool = Field(description="True if yosys finished without errors.")
    luts: int = Field(default=0, description="Number of LUT cells.")
    flip_flops: int = Field(default=0, description="Number of flip-flop cells.")
    cells: dict[str, int] = Field(default_factory=dict, description="Cell count by type.")
    timed_out: bool = Field(default=False, description="True if yosys hit the time limit.")
    errors: str = Field(default="", description="yosys errors, truncated.")


# The two models below are used as LLM structured output. They avoid defaults and free-form
# dictionaries so that they also fit strict JSON-schema modes. Checks that a schema cannot
# express are pydantic validators: an invalid answer from the model raises ValidationError.


class Port(BaseModel):
    """One port of the module to be designed."""

    name: str = Field(description="Verilog identifier: ASCII letters, digits and underscores.")
    direction: Literal["input", "output"]
    width: int = Field(description="Width in bits. Use 1 for a single wire.")
    description: str = Field(description="What the signal means.")

    @field_validator("name")
    @classmethod
    def _name_is_identifier(cls, value: str) -> str:
        if not is_identifier(value):
            raise ValueError(f"{value!r} is not a plain Verilog identifier")
        return value

    @field_validator("width")
    @classmethod
    def _width_is_positive(cls, value: int) -> int:
        if value < 1:
            raise ValueError("width must be at least 1")
        return value


class HdlSpec(BaseModel):
    """Structured specification of one Verilog module, written from a plain-language request."""

    module_name: str = Field(description="Name of the module, a snake_case Verilog identifier.")
    summary: str = Field(description="One sentence saying what the module does.")
    ports: list[Port] = Field(description="All ports, including clock and reset if needed.")
    behavior: str = Field(
        description=(
            "Precise behaviour: clocking, reset, what happens on every cycle. "
            "State every assumption made about an ambiguous request."
        )
    )
    test_scenarios: list[str] = Field(
        description="Concrete scenarios a testbench must check, each observable on the ports."
    )

    @field_validator("module_name")
    @classmethod
    def _module_name_is_identifier(cls, value: str) -> str:
        if not is_identifier(value):
            raise ValueError(f"{value!r} is not a plain Verilog identifier")
        return value

    @field_validator("ports")
    @classmethod
    def _ports_are_consistent(cls, ports: list[Port]) -> list[Port]:
        names = [port.name for port in ports]
        if len(names) != len(set(names)):
            raise ValueError("port names must be unique")
        if not any(port.direction == "output" for port in ports):
            raise ValueError("a module needs at least one output port")
        return ports

    @field_validator("test_scenarios")
    @classmethod
    def _has_test_scenarios(cls, scenarios: list[str]) -> list[str]:
        if not scenarios:
            raise ValueError("at least one test scenario is required")
        return scenarios


class CodeBundle(BaseModel):
    """A Verilog design together with the self-checking testbench written for it."""

    design: str = Field(description="Complete Verilog source of the module, nothing else.")
    testbench: str = Field(description="Complete Verilog source of the testbench module `tb`.")

    @field_validator("design", "testbench")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("source code must not be empty")
        return value
