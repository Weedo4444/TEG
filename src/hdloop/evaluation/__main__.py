"""Run the experiment: python -m hdloop.evaluation --rounds 4 --prefix loop."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from hdloop.agents.coder import build_coder_agent
from hdloop.agents.spec import build_spec_agent
from hdloop.config import load_settings
from hdloop.evaluation.experiment import run_experiment, summarize
from hdloop.evaluation.tasks import load_tasks
from hdloop.llm import build_chat_model


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="hdloop.evaluation", description=__doc__)
    parser.add_argument("--rounds", type=int, default=None, help="max Coder rounds per task")
    parser.add_argument("--prefix", required=True, help="experiment name, e.g. one-shot or loop")
    parser.add_argument("--tasks", nargs="*", help="task ids to run (default: all)")
    parser.add_argument("--langsmith", action="store_true", help="upload runs and scores")
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--out", type=Path, help="write the rows and the summary as JSON")
    args = parser.parse_args(argv)

    settings = load_settings()
    rounds = args.rounds or settings.max_rounds
    tasks = [t for t in load_tasks() if not args.tasks or t.id in args.tasks]
    if not tasks:
        print("error: no task matches --tasks", file=sys.stderr)
        return 2

    model = build_chat_model(settings)
    rows = run_experiment(
        tasks,
        build_spec_agent(model),
        build_coder_agent(model),
        max_rounds=rounds,
        prefix=args.prefix,
        langsmith=args.langsmith,
        concurrency=args.concurrency,
        metadata={"model": settings.model},
    )

    print(f"\n{'task':<12} {'rounds':>6} {'own tb':>7} {'reference':>10} {'synth':>6}")
    for row in rows:
        score = row.scores.get
        line = (
            f"{row.task_id:<12} {score('rounds_used', 0):>6.0f} "
            f"{score('own_testbench_passed', 0):>7.0f} {score('passes_reference_tb', 0):>10.0f} "
            f"{score('synthesizes', 0):>6.0f}"
        )
        print(line + (f"  ERROR {row.error}" if row.error else ""))
    summary = summarize(rows)
    print("\n" + "  ".join(f"{key}={value:.2f}" for key, value in summary.items()))
    if args.out:
        payload = {"summary": summary, "rows": [row.model_dump() for row in rows]}
        args.out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
