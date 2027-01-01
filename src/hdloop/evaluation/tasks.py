"""Evaluation tasks: a request, a golden design, a reference testbench and broken variants.

The reference testbench is written by hand and never by the agents. It is the ground truth:
a generated design counts as correct only if it passes this testbench, whatever the
testbench that the Coder wrote for itself said. The mutants are the golden design with one
deliberate bug each, and they show that the reference testbench can fail.
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel

DEFAULT_TASKS_DIR = Path(__file__).resolve().parents[3] / "evals" / "tasks"


class Mutant(BaseModel):
    """One deliberate bug: `old` must occur exactly once in the golden design."""

    name: str
    old: str
    new: str


class EvalTask(BaseModel):
    id: str
    description: str
    module_name: str
    golden: str
    reference_testbench: str
    mutants: list[Mutant]

    def mutated_designs(self) -> dict[str, str]:
        """The golden design with each mutation applied, by mutant name."""
        designs = {}
        for mutant in self.mutants:
            count = self.golden.count(mutant.old)
            if count != 1:
                raise ValueError(
                    f"{self.id}/{mutant.name}: {mutant.old!r} occurs {count} times, expected 1"
                )
            designs[mutant.name] = self.golden.replace(mutant.old, mutant.new)
        return designs


def load_tasks(root: Path | None = None) -> list[EvalTask]:
    """Load every task directory under `root`, sorted by id."""
    root = root or DEFAULT_TASKS_DIR
    tasks = []
    for task_dir in sorted(path for path in root.iterdir() if path.is_dir()):
        meta = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
        tasks.append(
            EvalTask(
                **meta,
                golden=(task_dir / "golden.v").read_text(encoding="utf-8"),
                reference_testbench=(task_dir / "reference_tb.v").read_text(encoding="utf-8"),
            )
        )
    return tasks
