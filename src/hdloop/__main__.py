"""Command line entry point: python -m hdloop "describe a circuit"."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from hdloop.agents.coder import DEFAULT_PROMPT_VERSION, PROMPT_VERSIONS, build_coder_agent
from hdloop.agents.spec import build_spec_agent, write_spec
from hdloop.config import load_settings
from hdloop.graph import run_loop
from hdloop.llm import build_chat_model
from hdloop.tools import ToolNotFoundError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="hdloop", description="Write and verify a Verilog module from a description."
    )
    parser.add_argument("description", help="the circuit to design, in Polish or English")
    parser.add_argument("--spec-only", action="store_true", help="print the specification and stop")
    parser.add_argument(
        "--coder-prompt", choices=sorted(PROMPT_VERSIONS), default=DEFAULT_PROMPT_VERSION
    )
    parser.add_argument("--out", type=Path, help="directory to write design.v and tb.v to")
    args = parser.parse_args(argv)

    settings = load_settings()
    model = build_chat_model(settings)
    spec = write_spec(args.description, build_spec_agent(model))
    print(spec.model_dump_json(indent=2))
    if args.spec_only:
        return 0

    try:
        result = run_loop(
            spec, build_coder_agent(model, args.coder_prompt), max_rounds=settings.max_rounds
        )
    except ToolNotFoundError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print()
    for attempt in result.attempts:
        print(f"round {attempt.round}: {attempt.report.summary()}")
    print(f"\n--- design ---\n{result.bundle.design}")
    print(f"\n--- testbench ---\n{result.bundle.testbench}")
    if result.verified:
        synthesis = result.report.synthesis
        print(
            f"\nVERIFIED in {result.rounds} round(s): "
            f"{synthesis.luts} LUT, {synthesis.flip_flops} FF."
        )
    else:
        print(
            f"\nNOT VERIFIED after {result.rounds} round(s).\n{result.report.feedback()}",
            file=sys.stderr,
        )

    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "design.v").write_text(result.bundle.design, encoding="utf-8", newline="\n")
        (args.out / "tb.v").write_text(result.bundle.testbench, encoding="utf-8", newline="\n")
    return 0 if result.verified else 1


if __name__ == "__main__":
    sys.exit(main())
