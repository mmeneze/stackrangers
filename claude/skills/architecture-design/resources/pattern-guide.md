# Which pattern, in which situation

Pick the **simplest** row that covers the real need. Moving down costs more code, more places to look
and more to learn: write in the ADR which need of today pays for it. Different parts of a system may
use different rows; the choice is per module, not per company.

## Structure
| Situation | Use | Do not use it when |
|---|---|---|
| script, prototype, one person, short life | **Simple modules**: functions grouped by subject | it already has users who depend on it |
| screens over tables, few rules | **Few layers**: screen or route → service → data | rules start to repeat across services |
| rich rules, many integrations, long life | **Clean Architecture, ports and adapters**: the domain imports nothing from outside; use cases around it; database, web and vendors at the edge | the domain would only pass data through |
| several subjects that change separately, one team or few | **Modular monolith**: each module has its own data and a small public interface | there is only one subject |
| a part must scale, deploy or fail alone, or has another team | **Separate service**, with that reason recorded | the reason is "cleaner code" (a module does that) |
| slow, repeatable or bursty work | **Queue and worker**: idempotent, with retry limits and a dead-letter path | the user needs the answer now |
| others react to something that happened | **Events**, with an owner and a version for each | one caller waits for one result (call it) |
| reads and writes have very different shape or load | **Separate read model** | one query and an index would do |
| legacy that must keep running | **Contain, then replace piece by piece**: a facade in front, new code beside the old, a translation layer between the models | nobody needs to change it (leave it) |

## Inside the code
| You see | Consider | Not before |
|---|---|---|
| `if type == …` repeated in several places | Strategy, or polymorphism | the third place |
| a vendor's names spread through the code | Adapter behind an interface the core owns | the first real integration |
| an object that is hard to build correctly | Factory or builder | building it goes wrong |
| the same steps with one that varies | a function that takes that step | the second real variation |
| queries copied between use cases | Repository per aggregate | the domain has rules to protect |
| a state with allowed and forbidden changes | explicit state machine | the third state |
| a value with rules (money, e-mail, tax id) | Value object | it is validated in two places |

## What holds in every row
- Rules of business live in one place, and a test reaches them without a database, network or clock.
- Dependencies point to what changes less. No circles.
- Each piece of data has one owner.
- The rules go in `docs/architecture.md` in a form a script can check. A rule nobody checks is a wish.
