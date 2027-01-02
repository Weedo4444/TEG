# HDLoop

Describe a digital circuit in plain language and get Verilog for an FPGA that has been
compiled, simulated against a testbench and synthesized for an Artix-7 (Nexys A7-100T).
An LLM writes the code. Real tools (`iverilog`, `yosys`) judge it, and their error messages go
back to the LLM until the design works or a round limit is reached.

Course project for "Technologie generatywne" (PJATK). Work in progress.

## Status

| Part | State |
|---|---|
| Tool wrappers: simulate with `iverilog`/`vvp`, synthesize with `yosys` | done, tested |
| Spec agent (description to structured spec), `python -m hdloop "..." --spec-only` | done, run once on the real model |
| Coder agent (Verilog + testbench) and Coder <-> Verifier loop in LangGraph, `python -m hdloop "..."` | done; run on the real model for one request (verified in 1 and 3 rounds); no systematic measurement yet |
| Evaluation tasks: 12 requests with hand-written reference testbenches and 36 mutants (`evals/tasks`) | done, checked with real iverilog/yosys; the experiments themselves are not run yet |
| Experiment runner, `python -m hdloop.evaluation --prefix NAME --rounds N [--langsmith]` | done; run on the real model |
| First measurements (12 tasks, 3 runs each, 4 settings), `docs/evaluation.md` | done: loop 100% correct vs 92% in one round (not significant); prompt v2 did not help |
| Coder and Verifier agents in a LangGraph loop | planned |
| RAG over Nexys A7 constraints and HDL examples | planned |
| Human approval step and programming the board with Vivado | planned |
| Evaluation in LangSmith | planned |

Architecture and design decisions: [docs/architecture.md](docs/architecture.md).

## Requirements

- Python 3.13 or newer and [uv](https://docs.astral.sh/uv/)
- `iverilog`, `vvp` and `yosys` on `PATH`
  - Windows: [OSS CAD Suite](https://github.com/YosysHQ/oss-cad-suite-build/releases), unpack
    it and add its `bin` and `lib` folders to `PATH`
  - Ubuntu: `sudo apt install iverilog yosys`
- Vivado (only for the optional step of programming the board)

## Quick start

```powershell
uv sync --group dev
copy .env.example .env      # then fill in the keys
uv run pytest
```

Tests marked `integration` need the HDL tools and are skipped when they are missing.
Run only the fast tests with `uv run pytest -m "not integration"`.

## Configuration

Copy `.env.example` to `.env` and fill it in. `.env` is ignored by git and must never be
committed.

## Development

```powershell
uv run ruff check .
uv run ruff format .
uv run pre-commit install    # checks run on every commit
```

CI (GitHub Actions) runs lint and all tests, including integration tests, on every push and
pull request.

## Use of coding agents

AI coding agents were used in this project. What they were used for, how they were configured
and what had to be fixed by hand is in [AGENTS_REPORT.md](AGENTS_REPORT.md). Conventions the
agents follow are in [AGENTS.md](AGENTS.md).
