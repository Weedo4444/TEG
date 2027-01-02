# AGENTS.md

Instructions for AI coding agents working in this repository.

## Project

HDLoop turns a plain-language circuit description into Verilog that is compiled, simulated
and synthesized by real tools (`iverilog`, `yosys`). The pipeline is a LangGraph loop of LLM
agents. See `README.md` for status and `docs/architecture.md` for design.

## Commands

```
uv sync --group dev                 # install
uv run pytest                       # all tests (integration tests need iverilog, vvp, yosys)
uv run pytest -m "not integration"  # fast tests only
uv run ruff check .                 # lint
uv run ruff format .                # format
```

Run lint and tests before saying that a task is done.

## Layout

```
src/hdloop/          package (src layout)
  config.py          settings from environment variables
  schemas.py         pydantic models that cross tool and agent boundaries
  llm.py             builds the chat model from the settings
  agents/spec.py     Spec agent: description to HdlSpec (structured output)
  agents/coder.py    Coder agent: HdlSpec (+ previous attempt and report) to CodeBundle
  verify.py          Verifier: structural checks, simulation, synthesis; builds the feedback text
  graph.py           LangGraph loop code -> verify -> code, stops when verified or at max_rounds
  evaluation/tasks.py  Loader for the evaluation tasks in evals/tasks (request, golden design,
                     reference testbench, mutants)
  evaluation/experiment.py  Runs the pipeline on every task and grades it with the reference
                     testbench; locally or as a LangSmith experiment
  evaluation/__main__.py    CLI: python -m hdloop.evaluation
  tools/hdl.py       wrappers around iverilog, vvp and yosys
tests/               pytest; tests/data holds small Verilog fixtures
docs/                architecture notes
```

## Conventions

- Python 3.13, type hints on public functions, line length 100, code formatted by ruff.
- Code, comments, docs and commit messages are in English.
- Data that crosses a boundary (tool to agent, agent to agent) is a pydantic model.
- Call external programs with `subprocess` and a list of arguments. Never use `shell=True`.
  Validate anything an LLM produced before it goes into a command or a script.
- Tool wrappers return errors as data. They raise only for a missing tool or a bad argument.
- One logical change per commit, imperative mood ("Add synthesis wrapper").
- Work on a branch and open a pull request. Do not commit to `main` directly.

## Testbench convention

A simulation passes only if it prints `TEST PASSED` and never prints `TEST FAILED`, exits
cleanly and calls `$finish`. Details in `docs/architecture.md`.

## Boundaries

- Never read, print or commit `.env` or any API key. Use `.env.example` for names of variables.
- Reference testbenches for evaluation are hand-written ground truth. Do not edit them to make
  a test pass. If one looks wrong, say so and stop.
- Do not claim that something works unless a command was run that shows it.
- Record the use of agents in `AGENTS_REPORT.md` when you do a substantial piece of work.

The reference testbenches in `evals/tasks/*/reference_tb.v` are the ground truth of the
evaluation. Do not edit one to make a design or a test pass.
