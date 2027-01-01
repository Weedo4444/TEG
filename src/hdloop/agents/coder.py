"""Coder agent: writes a Verilog design and its testbench from an `HdlSpec`.

On later rounds it also gets its previous attempt and the verifier's report, and fixes them.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from langchain_core.prompts import ChatPromptTemplate

from hdloop.schemas import CodeBundle, HdlSpec

if TYPE_CHECKING:
    from langchain_core.language_models import BaseChatModel
    from langchain_core.runnables import Runnable

CODER_SYSTEM_PROMPT = """\
You are a digital design engineer writing Verilog for a Xilinx Artix-7 FPGA. Given a \
specification of ONE module, write the design and a self-checking testbench.

Design rules:
- Plain synthesizable Verilog (Verilog-2001 style is preferred; it is compiled with \
iverilog -g2012 and synthesized with yosys for Xilinx 7-series).
- The module name and every port name, direction and width must match the specification \
exactly. Use the clock and reset exactly as the specification describes.
- No delays, no initial blocks and no $display in the design. Use non-blocking assignments \
in clocked always blocks.

Testbench rules:
- The testbench module is named tb, has no ports and instantiates the design by name \
(instance name dut) with named port connections.
- Generate the clock in the testbench. Drive inputs, wait for a clock edge, then wait 1 time \
unit before reading outputs, and compare with !== so that unknown values count as failures.
- Derive every expected value from the SPECIFICATION, never from the design you wrote. Cover \
every test scenario in the specification.
- On the first mismatch print a line starting with TEST FAILED that says what was expected \
and what was seen, then call $finish. If all checks pass print exactly TEST PASSED and call \
$finish. The testbench must always reach $finish; add a watchdog that prints TEST FAILED and \
finishes if the simulation runs too long.
- Put only code in the two fields: no markdown fences, no explanations.

When you are given a previous attempt and a verifier report, fix the problem it describes. \
Decide from the specification whether the design or the testbench is wrong. Never weaken \
or remove a check just to make a wrong design pass.
"""

CODER_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", CODER_SYSTEM_PROMPT),
        ("human", "Specification (JSON):\n{spec}\n\n{revision}"),
    ]
)


def build_coder_agent(model: BaseChatModel) -> Runnable[dict[str, str], CodeBundle]:
    """Chain the prompt with a model that answers in the `CodeBundle` schema."""
    return CODER_PROMPT | model.with_structured_output(CodeBundle)


def format_revision(previous: CodeBundle | None, feedback: str) -> str:
    """Text that shows the previous attempt and why it failed; empty for the first attempt."""
    if previous is None or not feedback:
        return "Write the design and the testbench."
    return (
        "Your previous attempt failed verification.\n\n"
        f"Previous design:\n{previous.design}\n\n"
        f"Previous testbench:\n{previous.testbench}\n\n"
        f"Verifier report:\n{feedback}\n\n"
        "Write corrected versions of both files."
    )


def write_code(
    spec: HdlSpec,
    agent: Runnable[dict[str, str], CodeBundle],
    *,
    previous: CodeBundle | None = None,
    feedback: str = "",
) -> CodeBundle:
    """Run the Coder agent, on a first attempt or as a revision of `previous`."""
    return agent.invoke(
        {"spec": spec.model_dump_json(indent=2), "revision": format_revision(previous, feedback)}
    )
