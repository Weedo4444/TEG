"""Fakes shared by several test modules."""

from __future__ import annotations

from langchain_core.runnables import RunnableLambda


class ScriptedCoder:
    """Returns the given bundles in order and records what it was asked each time."""

    def __init__(self, *bundles):
        self.bundles = list(bundles)
        self.calls = []

    def as_runnable(self):
        def fake(inputs):
            self.calls.append(inputs)
            return self.bundles[len(self.calls) - 1]

        return RunnableLambda(fake)
