# Evaluation

What is measured, how, and what the numbers say. The raw results are in `results/`.

## Method

- **Tasks:** 12 requests in Polish (`evals/tasks`): counters, a shift register, an edge detector,
  a PWM generator, a sequence detector, a multiplexer, an ALU and a priority encoder. Each task
  has a golden design, a hand-written **reference testbench** and three **mutants** (the golden
  design with one deliberate bug). `tests/test_eval_tasks.py` checks that every reference
  testbench passes its golden design and rejects all 36 mutants.
- **Ground truth:** a generated design is correct only if it passes the reference testbench. The
  testbench written by the Coder is never used for grading, because it can be wrong itself.
- **Runs:** 3 runs per task and setting (36 runs), model `gpt-5.4-mini`, because the model is random.
- **Settings:** `one-shot` is a single Coder round, `loop` is up to 4 rounds with feedback from the
  verifier. Prompt `v1` is the baseline. Prompt `v2` adds a model-based testbench pattern.
- **Metrics:** `reference` is the share of designs that pass the reference testbench.
  `own tb` is the share that the pipeline itself accepted (its verifier, against the Coder's own
  testbench). `false positive` is a design the pipeline accepted but the reference rejects.
  `false alarm` is a correct design that the pipeline rejected because its own testbench was wrong.

## Results

| setting | prompt | reference | own tb | false positive | false alarm | synthesizes | mean rounds |
|---|---|---|---|---|---|---|---|
| one-shot | v1 | 0.92 | 0.56 | 0.00 | 0.36 | 0.94 | 1.00 |
| loop | v1 | 1.00 | 0.89 | 0.00 | 0.11 | 1.00 | 1.75 |
| one-shot | v2 | 0.86 | 0.50 | 0.00 | 0.36 | 0.92 | 1.00 |
| loop | v2 | 0.97 | 0.81 | 0.00 | 0.17 | 1.00 | 1.94 |

Files: `results/one-shot-x3.json`, `results/loop-x3.json`, `results/one-shot-v2-x3.json`,
`results/loop-v2-x3.json`.

## What the numbers say

- **No wrong design was accepted.** The verifier produced no false positive in any of the 144 runs.
- **The loop helps a little with correctness and a lot with acceptance.** It raised the share of
  correct designs from 0.92 to 1.00 (prompt v1) and the share accepted by the pipeline from 0.56 to
  0.89, at the price of 1.75 rounds on average. The correctness difference (3 failures against 0 in
  36 runs) is not statistically significant (Fisher exact test, one-sided p = 0.12).
- **The weak point is the Coder's own testbench.** In one round it rejects about a third of the
  correct designs. The loop repairs most of these, and some tasks (`tick4`, `seq101`, `shift8`) still
  need several rounds for a design that was right from the start.
- **Prompt v2 did not help.** The hypothesis was that a model-based testbench pattern would lower
  the number of false alarms. It did not (0.36 against 0.36 in one round, 0.17 against 0.11 in the
  loop). The differences are within the noise, so v2 is not shown to be worse either. v1 is the default.

## Limitations

- The tasks are small and precisely described. A design that is correct on the first try is the
  normal case, so the benchmark cannot show a large gain from the loop or from anything else.
- 36 runs per setting, one model, one run of each experiment. Differences of a few percentage points
  are noise.
- The reference testbenches were written by the same agent that wrote the prompt example in v2,
  so their styles are similar. The mutants show that they catch these bugs, not all bugs.
- Only simulation and synthesis with open-source tools are checked (iverilog, yosys). Timing and
  behaviour on the board are not measured.
