@AGENTS.md

## Claude Code

- For any change that touches more than one module, propose a plan first and wait for approval.
- After editing code, run `uv run ruff check .` and `uv run pytest -m "not integration"`.
- Shared settings are in `.claude/settings.json`: `.env` cannot be read, and the test and lint
  commands run without asking.
