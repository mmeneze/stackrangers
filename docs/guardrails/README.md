# Guardrail cards

A guardrail card says, in plain language, what one guardrail of StackRangers blocks, what it asks
you to approve and what it lets through, and which test proves each of those claims. You can trust
the guardrails without reading the hook code.

| Card | Guardrail |
|---|---|
| [deploy.md](deploy.md) | the `deploy` group of the gate: pushes, publishes and production deploys |
| [stop-guard.md](stop-guard.md) | the completion check: no ending a turn with untested code |

## Format

One card per group of `claude/hooks/gate-policy.json`, and one per hook that is not part of the
gate. Always these sections, in this order:

1. **What it does** and **when it acts**: one sentence each.
2. **Decisions**: a table of *decision · exact case · proof*. A case is the exact command (or event)
   a test feeds the guardrail. A row with no test says `NO TEST`; it is never left blank.
3. **If the guardrail itself fails**: does it block everything or let everything through, and the
   test that shows it.
4. **What protects the guardrail**: what stops the agent from switching it off, and the test.
5. **Known limits**: what it does not catch, each with a case that a test pins as it behaves
   today. If someone closes a limit, the test fails and the card is updated in the same change.
6. **Breaches found so far**: date or version, what slipped through, the fix and its regression test.
7. **Why**: one or two sentences from a maintainer. A model may propose it, marked as proposed.
8. **Verified**: the version and how the tests ran.

Rules: at most about 60 lines per card, one case per row (the full list of cases lives in the
test), and limits are mandatory. A card with no limits is incomplete, not perfect.

The cards are checked by `tests/test_guardrail_cards.py`, together with the existing gate and
stop-guard tests it cites.
