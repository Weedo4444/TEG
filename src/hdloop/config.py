"""Runtime configuration read from environment variables (a local .env in development)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

DEFAULT_MODEL = "gpt-5.4-mini"
DEFAULT_MAX_ROUNDS = 4


@dataclass(frozen=True)
class Settings:
    """Non-secret settings. API keys are read by the LangChain and LangSmith clients themselves."""

    model: str
    max_rounds: int


def load_settings() -> Settings:
    """Load settings from the environment, after reading a .env file if one exists."""
    load_dotenv()
    return Settings(
        model=os.getenv("HDLOOP_MODEL", DEFAULT_MODEL),
        max_rounds=int(os.getenv("HDLOOP_MAX_ROUNDS", str(DEFAULT_MAX_ROUNDS))),
    )
