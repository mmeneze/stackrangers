---
name: eval-harness
description: >
  Defines and versions evals as the "test suite" of AI behavior, with an EXECUTABLE runner
  (stdlib-only). Use whenever a feature touches prompts, model choice, RAG or the agent loop,
  even without an explicit request. An eval regression blocks the merge.
---

# Eval harness (eval-driven development), executable

AI behavior is not covered by ordinary unit tests. Treat evals as the test suite of that
behavior, and actually run them with the runner in this folder:

```bash
bash .claude/hooks/py.sh .claude/skills/eval-harness/scripts/run_evals.py          # run and compare with the baseline
bash .claude/hooks/py.sh .claude/skills/eval-harness/scripts/run_evals.py --help   # options
```

## When to use
Whenever the change touches prompts, model choice, RAG or the agent loop, even without an
explicit request. A regression in the regression set **blocks the merge**.

## Bootstrap in a product (first time)
1. Create the `evals/tasks/` folder at the product root.
2. Copy [`resources/example-task.json`](resources/example-task.json) to `evals/tasks/` and adapt
   it; the full format is in [`resources/tasks-schema.md`](resources/tasks-schema.md).
3. **Mine 20–50 cases from REAL FAILURES** (bugs that reached production, support tickets,
   manual release checks). A good task = two experts would give the same pass/fail verdict.
   Grade the **outcome**, not the path.
4. Run `bash .claude/hooks/py.sh .claude/skills/eval-harness/scripts/run_evals.py` and, with
   the human approving the initial verdicts, `--update-baseline` to save the first baseline.

## Principles (non-negotiable)
- **Regression set ≈ 100%**: a `kind: regression` task that drops against the baseline ⇒
  exit 1 ⇒ merge blocked. `kind: capability` measures progress and does not block.
- **Graders per dimension**: code (`exact`/`contains`/`regex`/`command`) for the objective;
  `llm_judge` for the subjective (the runner **does not call any API**: it queues entries in
  `pending-judgement.json` and the `ranger-eval-runner` subagent judges them); pairwise, comparing two
  `results/<timestamp>.json`, to compare versions; a **human** for the ambiguous.
- **Cost/latency per case**: `budget.max_seconds` (and `max_tokens` in judging); a blown
  budget = failure.
- **Production errors become fixed cases** in the regression set.

## Policy
- **A regression blocks the merge** (runner exit 1 on a `regression` task).
- **The baseline only changes with human approval**: `--update-baseline` is a gated action;
  the agent never runs it on its own decision.
- **The result feeds readiness**: the `release-readiness` checklist requires green evals and
  an intact baseline before any GO.

Run the evals through the `ranger-eval-runner` subagent (it runs the runner, judges the `llm_judge`
queue and reports only the regressions).
