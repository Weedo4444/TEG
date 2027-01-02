"""Spec agent: turns a plain-language request into a typed `HdlSpec`."""

from __future__ import annotations

from typing import TYPE_CHECKING

from langchain_core.prompts import ChatPromptTemplate

from hdloop.schemas import HdlSpec

if TYPE_CHECKING:
    from langchain_core.language_models import BaseChatModel
    from langchain_core.runnables import Runnable

SPEC_SYSTEM_PROMPT = """\
You are a digital design engineer. Turn the user's request into a specification of ONE \
Verilog module.

Rules:
- The request may be in Polish or English. Write every field of the specification in English.
- Use one clock named clk (rising edge) and, if the design needs a reset, a synchronous \
active-high reset named rst. Use other conventions only if the request says so.
- Module and port names are lowercase snake_case ASCII identifiers. If the request names the \
module or its ports, use exactly those names, widths and directions.
- Do not add features that were not asked for. If the request is ambiguous, choose the \
simplest reading and state that assumption in `behavior`.
- `behavior` must be precise enough to write the module from it without guessing: what \
happens on every clock cycle, at reset, and at the limits of any counter or range.
- `test_scenarios` are concrete checks a testbench can do by driving inputs and reading \
outputs, for example "after reset the output is 0" or "after 16 cycles the count wraps to 0".
"""

SPEC_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", SPEC_SYSTEM_PROMPT),
        ("human", "{description}"),
    ]
)


def build_spec_agent(model: BaseChatModel) -> Runnable[dict[str, str], HdlSpec]:
    """Chain the prompt with a model that answers in the `HdlSpec` schema."""
    return SPEC_PROMPT | model.with_structured_output(HdlSpec)


def write_spec(description: str, agent: Runnable[dict[str, str], HdlSpec]) -> HdlSpec:
    """Run the Spec agent on a description. Raises ValueError if the description is blank."""
    if not description.strip():
        raise ValueError("description must not be empty")
    return agent.invoke({"description": description})
