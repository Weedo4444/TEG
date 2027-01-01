"""Construction of the chat model used by the agents."""

from __future__ import annotations

from langchain_openai import ChatOpenAI

from hdloop.config import Settings


def build_chat_model(settings: Settings) -> ChatOpenAI:
    """Create the chat model named in the settings. Needs OPENAI_API_KEY in the environment."""
    return ChatOpenAI(model=settings.model)
