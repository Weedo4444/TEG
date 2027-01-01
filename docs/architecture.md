# Architecture

Status: the tool layer exists. The agents, RAG and evaluation are planned and marked as such.

## Goal

Turn a plain-language description of a circuit into Verilog that is compiled, simulated and
synthesized, with every claim of "it works" backed by a tool run.

## Pipeline (planned)

```
description -> Spec -> RAG -> Coder <-> Verifier -> human approval -> Vivado -> Nexys A7-100T
```

| Step | Kind | What it does |
|---|---|---|
| Spec | LLM, structured output | Turns the description into a typed spec: module name, ports, behaviour. |
| RAG | retrieval (FAISS) | Supplies Nexys A7 pin constraints and HDL examples to the Coder. |
| Coder | LLM | Writes the Verilog module and a testbench. |
| Verifier | tools | Runs `iverilog`/`vvp` and `yosys` and returns results as data. |
| Loop | LangGraph edge | Sends errors back to the Coder. Stops at `max_rounds`. |
| Human approval | LangGraph `interrupt` | A person confirms before anything is programmed on the board. |
| Vivado | tool, optional | Builds the bitstream and programs the board. |

## Tool layer (implemented)

`hdloop.tools.hdl` wraps the command-line tools.

- `run_simulation(design, testbench, top="tb", timeout_s=30)` compiles with `iverilog -g2012`
  and runs `vvp`.
- `run_synthesis(design, top, timeout_s=60)` runs `yosys` with `synth_xilinx` and reads the
  cell counts from `stat -json`.

Design decisions:

- **Errors are data.** Compile errors, failing testbenches and timeouts come back as a
  `SimulationResult` or `SynthesisResult`, so an agent can read them. Exceptions are reserved
  for a missing tool and for unsafe arguments.
- **Pass means an explicit marker.** A simulation passes only if it exits cleanly, prints
  `TEST PASSED` and never prints `TEST FAILED`. A testbench that checks nothing does not pass.
- **Timeouts.** A testbench without `$finish` simulates forever, so every step has a time limit.
- **No shell.** Commands are lists of arguments. The `top` name goes into a yosys script, so
  it must be a plain identifier.
- **Temporary directories.** Each call works in its own temporary directory, so calls do not
  interfere.
- **Bounded output.** Long tool output is truncated before it reaches an LLM.

## Testbench convention

Every testbench, whether written by an agent or by hand, must:

1. have a top module named `tb` (or pass `top=` explicitly),
2. print `TEST PASSED` when all checks pass,
3. print `TEST FAILED` with the reason on the first failed check,
4. call `$finish` on every path.

## Evaluation (planned)

A set of tasks, each with a hand-written reference testbench, is run through the pipeline and
scored in LangSmith: does it compile, does it pass the reference testbench, does it
synthesize, which tools were called. Testbenches written by the agent itself are a weak
signal, because a wrong design can pass a wrong testbench. Only the hand-written ones count as
ground truth. Results and failure cases will be described in this file once they exist.
