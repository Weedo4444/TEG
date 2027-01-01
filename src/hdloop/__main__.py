"""Command line entry point: python -m hdloop "describe a circuit"."""

from __future__ import annotations

import argparse
import sys

from hdloop.agents.spec import build_spec_agent, write_spec
from hdloop.config import load_settings
from hdloop.llm import build_chat_model


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="hdloop", description="Write a specification of a Verilog module from a description."
    )
    parser.add_argument("description", help="the circuit to design, in Polish or English")
    args = parser.parse_args(argv)

    settings = load_settings()
    agent = build_spec_agent(build_chat_model(settings))
    spec = write_spec(args.description, agent)
    print(spec.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
