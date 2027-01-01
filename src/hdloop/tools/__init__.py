"""Wrappers around the command-line HDL tools."""

from hdloop.tools.hdl import (
    ToolNotFoundError,
    run_simulation,
    run_synthesis,
)

__all__ = ["ToolNotFoundError", "run_simulation", "run_synthesis"]
