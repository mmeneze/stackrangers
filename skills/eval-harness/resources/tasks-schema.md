# Eval task format (`evals/tasks/*.json`)

> **Golden rule: start with 20–50 simple tasks taken from REAL FAILURES**: bugs that reached
> production, support tickets, manual release checks. A good task is one where **two experts
> would give the same pass/fail verdict**. Grade the **OUTCOME**, not the path (never require a
> specific sequence of tools/steps).

## Folder layout in the product
```
evals/
  tasks/*.json                    # one task per file, or a list of tasks per file
  baseline.json                   # reference verdict {id: {pass, seconds}}
  results/<timestamp>.json        # written on every runner execution
  results/pending-judgement.json  # queue for the agent to judge (llm_judge tasks)
```

## Task fields
| Field | Required | Values |
|---|---|---|
| `id` | yes | unique slug (e.g. `invoice-parse-receipt-without-total`) |
| `kind` | yes | `regression` (must pass ~100%; a drop **blocks the merge**) or `capability` (measures progress; does not block) |
| `input` | yes | the case input (string; goes to the `check.command`'s stdin) |
| `check.type` | yes | `exact` \| `contains` \| `regex` \| `command` \| `llm_judge` |
| `check.command` | for exact/contains/regex/command | shell command that receives `input` on **stdin**; for `exact`/`contains`/`regex` stdout is compared; for `command` it passes on **exit 0** |
| `check.expected` | for exact/contains | expected value |
| `check.pattern` | for regex | regex applied to stdout |
| `check.criteria` | for llm_judge | the judging criterion the agent applies |
| `budget.max_seconds` | no (default 120) | exceeded ⇒ the task **fails** |
| `budget.max_tokens` | no | applied to `llm_judge` through the agent's judgement; exceeded ⇒ fails |

## Graders per dimension (when to use each `check.type`)
- **Code for the objective** (`exact`/`contains`/`regex`/`command`): everything with a
  deterministic answer: parsing, calculation, format, exit code of the product's real
  behavior. `command` is how you plug in the real product (CLI, script, a call to the app's API).
- **LLM-as-judge** (`llm_judge`) for the subjective: tone, usefulness, coverage of a summary.
  The runner **does not call any API**: it queues the entry in `pending-judgement.json` and the
  `ranger-eval-runner` subagent judges it against the `criteria` and writes the verdict.
- **Pairwise** to compare versions: run the runner on each version and compare the
  `results/<timestamp>.json` files (the `ranger-eval-runner` reports the delta).
- **A human** for the ambiguous: if two experts would disagree on the verdict, the task does
  not belong in the harness; refine it or leave it out.

## Example 1 — `exact` (deterministic parser)
```json
{
  "id": "receipt-simple-total",
  "kind": "regression",
  "input": "MARKET X\nRICE 5KG 25.90\nTOTAL 25.90",
  "check": {
    "type": "exact",
    "command": "node scripts/parse-receipt-cli.js --field total",
    "expected": "25.90"
  },
  "budget": { "max_seconds": 10 }
}
```

## Example 2 — `command` (the product's real behavior; passes on exit 0)
```json
{
  "id": "webhook-rejects-unsigned-payload",
  "kind": "regression",
  "input": "{\"body\": {\"msg\": \"hi\"}, \"headers\": {}}",
  "check": {
    "type": "command",
    "command": "node scripts/eval-webhook-auth.js --expect-status 401"
  },
  "budget": { "max_seconds": 15 }
}
```

## Example 3 — `llm_judge` (subjective; the agent judges, not the runner)
```json
{
  "id": "invoice-summary-covers-key-items",
  "kind": "capability",
  "input": "invoice with 3 unusual streaming charges and 1 refund",
  "check": {
    "type": "llm_judge",
    "command": "node scripts/summarize-invoice-cli.js",
    "criteria": "The summary mentions the 3 unusual charges AND the refund, without making up amounts. Passes only if all four items appear."
  },
  "budget": { "max_seconds": 60, "max_tokens": 4000 }
}
```

## Baseline (`evals/baseline.json`)
```json
{
  "receipt-simple-total": { "pass": true, "seconds": 0.4 },
  "webhook-rejects-unsigned-payload": { "pass": true, "seconds": 1.1 }
}
```
Regression = a task with `pass: true` in the baseline that failed now. `--update-baseline`
promotes the current results to the baseline, **only with explicit human approval**.
