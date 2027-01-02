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

CODER_SYSTEM_PROMPT_V1 = """\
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

# v2 adds a testbench pattern. It did not help in the measurements (docs/evaluation.md), so v1 is
# the default and v2 is kept to make the comparison reproducible.
# The Coder's own testbenches were the weak point of v1: they often
# rejected a correct design because of an off-by-one in the expected timing. The pattern replaces
# that reasoning with a behavioural model that is advanced on the same clock edge as the design.
# The example module is not one of the evaluation tasks.
TESTBENCH_PATTERN = """
Testbench pattern for clocked modules (follow its structure; the module here is only an example):
- Keep a behavioural model of the module in the testbench. It is updated with non-blocking \
assignments on every rising clock edge, from the same inputs as the design.
- Change the inputs on the falling edge, so that they are stable at the rising edge. Use random \
inputs, and assert reset at random moments too, not only at the start.
- Compare the design output with the model just before each rising edge (before the model is \
updated). Do not write expected values by hand for a fixed sequence.
- For purely combinational modules: apply inputs, wait 1 time unit, compare with an expression.

module tb;
  reg clk = 0, rst = 1, en = 0;
  wire q;
  reg model_q;
  reg started = 0;
  integer cycle = 0;
  toggle_en dut(.clk(clk), .rst(rst), .en(en), .q(q));
  always #5 clk = ~clk;
  always @(posedge clk) begin
    if (started && q !== model_q) begin
      $display("TEST FAILED: cycle %0d, q=%b, expected %b", cycle, q, model_q);
      $finish;
    end
    started <= 1;
    model_q <= rst ? 1'b0 : (en ? ~model_q : model_q);
  end
  always @(negedge clk) begin
    cycle = cycle + 1;
    rst = (cycle < 3) || ($urandom % 20 == 0);
    en = $urandom;
  end
  initial begin
    repeat (2000) @(negedge clk);
    $display("TEST PASSED");
    $finish;
  end
  initial begin
    #100000;
    $display("TEST FAILED: watchdog timeout");
    $finish;
  end
endmodule
"""

CODER_SYSTEM_PROMPT_V2 = CODER_SYSTEM_PROMPT_V1 + TESTBENCH_PATTERN

PROMPT_VERSIONS = {"v1": CODER_SYSTEM_PROMPT_V1, "v2": CODER_SYSTEM_PROMPT_V2}
DEFAULT_PROMPT_VERSION = "v1"


def make_prompt(version: str = DEFAULT_PROMPT_VERSION) -> ChatPromptTemplate:
    """The Coder prompt in the given version. Raises ValueError for an unknown version."""
    if version not in PROMPT_VERSIONS:
        raise ValueError(
            f"unknown prompt version {version!r}; choose from {sorted(PROMPT_VERSIONS)}"
        )
    return ChatPromptTemplate.from_messages(
        [
            ("system", PROMPT_VERSIONS[version]),
            ("human", "Specification (JSON):\n{spec}\n\n{revision}"),
        ]
    )


CODER_SYSTEM_PROMPT = PROMPT_VERSIONS[DEFAULT_PROMPT_VERSION]
CODER_PROMPT = make_prompt()


def build_coder_agent(
    model: BaseChatModel, version: str = DEFAULT_PROMPT_VERSION
) -> Runnable[dict[str, str], CodeBundle]:
    """Chain the prompt with a model that answers in the `CodeBundle` schema."""
    return make_prompt(version) | model.with_structured_output(CodeBundle)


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
