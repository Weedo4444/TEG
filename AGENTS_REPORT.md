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
