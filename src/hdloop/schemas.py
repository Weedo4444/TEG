"""Data that crosses the boundary between the verification tools and the agents."""

from __future__ import annotations

from pydantic import BaseModel, Field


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
