"""Run the experiment: python -m hdloop.evaluation --rounds 4 --prefix loop."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from hdloop.agents.coder import DEFAULT_PROMPT_VERSION, PROMPT_VERSIONS, build_coder_agent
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
    parser.add_argument("--concurrency", type=int, default=1, help="tasks run in parallel")
    parser.add_argument(
        "--coder-prompt", choices=sorted(PROMPT_VERSIONS), default=DEFAULT_PROMPT_VERSION
    )
    parser.add_argument("--repeat", type=int, default=1, help="runs per task; the model is random")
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
        build_coder_agent(model, args.coder_prompt),
        max_rounds=rounds,
        prefix=args.prefix,
        langsmith=args.langsmith,
        concurrency=args.concurrency,
        repetitions=args.repeat,
        metadata={"model": settings.model, "coder_prompt": args.coder_prompt},
    )

    print(f"\n{'task':<12} {'runs':>4} {'rounds':>7} {'own tb':>7} {'reference':>10} {'synth':>6}")
    for task_id in sorted({row.task_id for row in rows}):
        group = [row for row in rows if row.task_id == task_id]

        def mean(key: str, group=group) -> float:
            return sum(row.scores.get(key, 0.0) for row in group) / len(group)

        errors = [row.error for row in group if row.error]
        print(
            f"{task_id:<12} {len(group):>4} {mean('rounds_used'):>7.1f} "
            f"{mean('own_testbench_passed'):>7.2f} {mean('passes_reference_tb'):>10.2f} "
            f"{mean('synthesizes'):>6.2f}" + (f"  ERROR {errors[0]}" if errors else "")
        )
    summary = summarize(rows)
    print("\n" + "  ".join(f"{key}={value:.2f}" for key, value in summary.items()))
    if args.out:
        meta = {
            "model": settings.model,
            "coder_prompt": args.coder_prompt,
            "max_rounds": rounds,
            "repeat": args.repeat,
            "prefix": args.prefix,
        }
        payload = {"meta": meta, "summary": summary, "rows": [row.model_dump() for row in rows]}
        text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
        args.out.write_text(text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
