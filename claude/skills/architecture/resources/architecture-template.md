---
project: <slug>
updated: <YYYY-MM-DD>
commit: <short sha this describes>
status: draft        # draft until a person confirms section 2 and the open questions
---
# Architecture of <project>

> How this project is built **today**, and the rules new code follows. One file per project,
> changed in the same PR as the code that changes the structure. What the product *does* lives in
> `docs/behavior/`; why a decision was made lives in `docs/adr/`.
> Mark a claim **verified** (with file:line) or **inferred** (say from what). Keep it under 300 lines.

## 1. In short
<3 to 5 sentences: what the system does, who uses it, how it runs, how old and how big it is>

## 2. Pattern
- **In use:** <the pattern the code follows, or "none consistent">, with 2 or 3 file:line.
- **Intended:** <the pattern the team wants; the same, or what an ADR says>
- **Where they differ:** <findings, by number>

## 3. Modules
| Module | Responsibility | Owns this data | Uses |
|---|---|---|---|
| `src/domain` | <one line> | <tables, files, none> | <modules> |

```mermaid
flowchart LR
  web --> application --> domain
  infrastructure --> application
```

## 4. Main flows
<the 3 to 5 that matter most to the business: entry file:line → modules crossed → data written>

## 5. Data and integrations
| What | Where it is touched | If it is down or slow |
|---|---|---|
| <database, API, queue, file, scheduled job> | <file:line> | <what the code does today> |

## 6. Rules
Checked by `architecture.py check`. Changing them needs a person and an ADR.

```json rules
{
  "layers": {
    "domain": {"paths": ["src/domain/**"], "may_use": [], "forbid": ["sqlalchemy", "requests"]},
    "application": {"paths": ["src/application/**"], "may_use": ["domain"]},
    "infrastructure": {"paths": ["src/infrastructure/**"], "may_use": ["application", "domain"]},
    "web": {"paths": ["src/web/**"], "may_use": ["application", "domain"]}
  },
  "no_cycles": true,
  "unmapped": "error",
  "ignore": []
}
```

Rules a script cannot check, for the reviewers:
- <e.g. a price is calculated only in the domain, never in a screen or a query>

## 7. Where new code goes
| You are adding | It goes in | Copy the style of |
|---|---|---|
| a business rule | | <file> |
| a screen or endpoint | | |
| a table or a query | | |
| a call to an outside service | | |
| a scheduled job | | |

## 8. Findings
> **Error**: breaks the pattern or works against the system. **Gap**: something it needs and does not
> have. **Risk**: works today, may hurt later. Numbers are never reused; a solved one leaves the file.

| # | Kind | What and where (file:line) | Verified? | What it causes | Direction |
|---|---|---|---|---|---|
| A-1 | error | | verified | | |

## 9. Safe to change?
| Area | Tests that protect it | Changes a year | Used by | Before touching it |
|---|---|---|---|---|
| <module> | none / some / good | | | <e.g. characterization tests for file:line> |

## 10. Open questions
<what the code does not say and a person must answer: who, what for, is it still used?>

## 11. Not read
<languages, folders, generated code, other repositories, databases and settings not covered>
