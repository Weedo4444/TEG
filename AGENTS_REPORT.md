# Coding agents report

This file is kept up to date during the project. Parts marked TODO are for the authors to fill
in from their own experience.

## Tools used

| Tool | Used for | Since |
|---|---|---|
| Claude (claude.ai, with access to the project folder) | Planning, and generating the first scaffold: configuration files, CI, docs, tool wrappers and their tests | 2027-01-01 |

TODO: add every other agent or assistant that is used (Codex, Copilot, Claude Code, and so on).

## Configuration

- `AGENTS.md`: project description, conventions, commands, boundaries.
- `CLAUDE.md`: imports `AGENTS.md` and adds Claude Code specific notes.
- `.claude/settings.json`: `.env` cannot be read; test and lint commands are pre-approved.

## Log

### 2027-01-01: scaffold and tool wrappers

What the agent produced: `pyproject.toml`, `.gitignore`, `.gitattributes`, `.env.example`,
pre-commit and CI configuration, README, architecture notes, `hdloop.tools.hdl` (simulation and
synthesis wrappers) and their unit and integration tests.

How it was checked by the agent: tests were run on Ubuntu with iverilog 12.0 and yosys 0.33.
They have not yet been run on the authors' Windows machine with OSS CAD Suite.

Worked: TODO
Did not work: TODO
Fixed by hand: TODO

### 2027-01-01: Spec agent

What the agent produced: `HdlSpec` and `Port` models with validators (`schemas.py`), the Spec
agent (`agents/spec.py`: prompt plus `with_structured_output`), `llm.py`, the command line entry
point `python -m hdloop`, and `tests/test_spec_agent.py`. The identifier check was moved from
`tools/hdl.py` into `schemas.py` so that tools and schemas share it.

How it was checked by the agent: lint and all 39 tests pass on Ubuntu. The tests use a fake model.
The schema was built offline against `ChatOpenAI`, so it is accepted by the LangChain wrapper.
It has NOT been run against a real model, so the quality of the prompt and the behaviour under
the real structured-output mode are unverified.

Worked: TODO
Did not work: TODO
Fixed by hand: TODO

### 2027-01-01: Coder agent and Coder <-> Verifier loop

What the agent produced: `CodeBundle` (`schemas.py`), the Coder agent (`agents/coder.py`), the
verifier (`verify.py`: structural checks, iverilog simulation, yosys synthesis, feedback text),
the LangGraph loop with `max_rounds` (`graph.py`), a CLI that runs the whole pipeline, and tests
(`test_coder_agent.py`, `test_graph.py`, `test_loop_integration.py`).

How it was checked by the agent: lint and all 61 tests pass on Ubuntu (fake Coder, real
iverilog and yosys). The Coder prompt has NOT been run against a real model, so how often the
loop converges is unknown until the evaluation.

Known weakness: the Coder writes both the design and its testbench, so a passing run proves the
design agrees with its own testbench, not with the specification. The evaluation uses
hand-written reference testbenches for that reason.

Worked: TODO
Did not work: TODO
Fixed by hand: TODO

### 2027-01-01: Evaluation tasks and CLI

What the agent produced: 12 evaluation tasks in `evals/tasks` (request in Polish, golden design,
hand-written reference testbench, 3 mutants each), the loader `evaluation/tasks.py`, a per-round
summary and a readable missing-tool error in the CLI, a Spec prompt rule to keep names given in
the request, and `tests/test_eval_tasks.py`, `tests/test_cli.py`. The testbenches were written by
the agent from a small template; the author must read them before presenting them as his own.

How it was checked by the agent: all 12 reference testbenches pass their golden design and reject
all 36 mutants (each with TEST FAILED, none timing out), on Ubuntu with iverilog 12.0. Lint and
all 129 tests pass there.

Known weakness: the mutants show that the testbenches detect these bugs, not that they detect
every bug. The tasks are small (counters, muxes, a detector), so results do not say how the
pipeline behaves on larger designs.

Worked: TODO
Did not work: TODO
Fixed by hand: TODO

### 2027-01-02: Experiment runner

What the agent produced: `evaluation/experiment.py` (target function, six evaluators, local and
LangSmith modes, summary), the CLI `python -m hdloop.evaluation`, and `tests/test_experiment.py`.
The key metric is `false_positive`: the pipeline accepted a design that the hand-written reference
testbench rejects.

How it was checked by the agent: 135 tests pass on Ubuntu. The experiment was run with a fake Spec
agent and a fake Coder only; a wrong design with a lenient testbench is correctly flagged as a
false positive. The LangSmith mode (`--langsmith`) could not be run by the agent (no network to
LangSmith), so it is untested. Local mode does not use `langsmith.evaluate`, because that call sent
traces even with upload disabled.

Worked: TODO
Did not work: TODO
Fixed by hand: TODO

### 2027-01-02: Coder prompt v2 and first repeated measurements

Measured (3 runs per task, 12 tasks, model gpt-5.4-mini, prompt v1): one round gave 92% correct
designs by the reference testbench, the loop (up to 4 rounds) 100%; the Coder's own testbench
accepted 56% and 89%, and the loop used 1.75 rounds on average. No false positives in either run.
With 36 runs per setting the difference in correctness (3 failures against 0) is not statistically
significant (Fisher exact test, one-sided p = 0.12).

What the agent produced after that: prompt v2 (`agents/coder.py`), which adds a model-based
testbench pattern, and the switch `--coder-prompt v1|v2`. The pattern's example module is not one
of the evaluation tasks; its example testbench was run with iverilog and passes a correct module and
rejects two wrong ones. The hypothesis was that v2 lowers the share of correct designs rejected by
the Coder's own testbench. It was measured (3 runs per task): it did not (false alarm 0.36 against 0.36 in one round,
0.17 against 0.11 in the loop), so v1 stays the default. See `docs/evaluation.md`.

Worked: TODO
Did not work: TODO
Fixed by hand: TODO
