# Architecture review lenses

Reference for `ranger-architect-reviewer` and for anyone writing an ADR. Each line is a check,
not a lecture. Read **section A** always, then only the sections the change type calls for
(table below). Cite the lens id in a finding, e.g. `B3 dependency rule`. Sources are at the end;
everything here is mainstream consensus unless it sits in section J.

| The plan touches… | Read |
|---|---|
| new module, layer, package or service boundary | A, B, C |
| data model, schema, migration | A, D |
| public API, event or file format, any contract others call | A, E |
| a new external integration, network call or queue | A, F |
| auth, permissions, payments, secrets, personal data | A, G (and ask for `ranger-security-auditor`) |
| config, deploy, runtime, jobs, scaling | A, H |
| a design pattern, framework or abstraction | A, C, I |
| several of the above | A plus each matching section |

## A. Always
- **A1 Problem fit** — the plan solves the stated problem; nothing is built for a need the spec does not have (YAGNI). The simplest design that meets the quality attributes wins.
- **A2 Named quality attributes** — the plan says which attributes drive it (performance, reliability, security, maintainability, compatibility, scalability, cost) and which it trades away. Unnamed means unexamined.
- **A3 Trade-offs explicit** — at least one rejected option with the reason. "Everything is a trade-off": a plan with no downside listed has not looked.
- **A4 Reversibility** — one-way doors (data loss, public contract, vendor lock, migration without rollback) are marked for the human gate and get an ADR; two-way doors should move fast.
- **A5 Failure and blast radius** — for each new dependency: what happens when it is slow, down or wrong, and how far the damage reaches.
- **A6 Fits the repo** — follows the layering, naming and conventions already there; a new way of doing an old thing needs a reason and a migration plan for the old way.
- **A7 Testable** — the design lets the core logic be tested without the network, the database or the clock (seams at the boundaries).

## B. Boundaries and dependencies
- **B1 Information hiding** — each module hides a decision likely to change (format, vendor, algorithm); callers cannot see it.
- **B2 High cohesion, low coupling** — things that change together live together; a change in one place should not force edits in many.
- **B3 Dependency rule** — source dependencies point inward, toward policy: domain logic imports no framework, database, HTTP or UI code. Frameworks and I/O sit at the edge behind interfaces the core owns (Clean Architecture; ports and adapters).
- **B4 Acyclic dependencies** — no cycles between modules or packages; depend in the direction of stability (volatile code depends on stable code, not the reverse).
- **B5 Deep modules** — a new module offers a small interface over substantial behavior; a thin pass-through layer or a class per method adds cost without hiding anything.
- **B6 Bounded contexts** — one model per context with its own language; integrate contexts through explicit translation (anti-corruption layer), never by sharing internal types or tables.
- **B7 Service split justified** — a new deployable needs an independent reason (scaling, team ownership, release cadence, fault isolation). Distributing a monolith's modules adds network failure, latency and consistency costs; a modular monolith is the default.

## C. Object and module design (SOLID, used as review questions)
- **C1 Single responsibility** — each module answers to one actor or reason to change.
- **C2 Open/closed** — the known axis of variation is extensible without editing callers; no speculative extension points for variation that does not exist yet.
- **C3 Substitutability** — implementations of an interface honor its contract (no "not supported" overrides, no stronger preconditions).
- **C4 Interface segregation** — clients depend only on what they use; no wide interface forced on narrow callers.
- **C5 Dependency inversion** — high-level policy depends on abstractions it defines; concrete details are injected, not constructed inside.
- **C6 Composition over inheritance** — inheritance only for a real is-a with shared invariants; otherwise compose.

## D. Data
- **D1 One owner** — each piece of data has one writer/owner; others read through its interface, not its tables.
- **D2 Invariants close to data** — business rules that must always hold are enforced in the domain or by constraints, not only in the UI or one caller.
- **D3 Expand, then contract** — schema changes ship as add new → migrate/dual-write → switch reads → remove old, so every step is deployable and reversible; no destructive step in the same release as the code that needs it.
- **D4 Migration safety** — idempotent, resumable, sized for real volume (lock time, batch size), with a tested rollback or an explicit "irreversible" gate.
- **D5 Consistency stated** — where data spans stores or services, the plan says which consistency it gets (transaction, outbox, eventual) and how duplicates and reordering are handled.

## E. Contracts and APIs
- **E1 Backward compatible by default** — additive changes only; removing or renaming a field, tightening validation or changing meaning is a breaking change that needs versioning and a deprecation window. Assume every observable behavior has a user (Hyrum's law).
- **E2 Consistent resource design** — nouns, standard methods, consistent names, pagination for any list that can grow, filtering bounded.
- **E3 Errors are part of the contract** — machine-readable error body (Problem Details, RFC 9457), stable codes, no internals or stack traces leaked.
- **E4 Idempotency** — retried writes are safe (idempotency key or natural key); event consumers tolerate duplicates.
- **E5 Contract tested** — the contract has a test or schema check on both sides, not only a doc.

## F. Integrations and distribution
- **F1 Network is unreliable** — every remote call has a timeout; retries are bounded with backoff and jitter, and only on idempotent operations.
- **F2 Contain failure** — circuit breaker or fallback for a dependency that can hang; bulkhead so one slow dependency cannot exhaust shared threads, connections or quota.
- **F3 Translate at the edge** — vendor models stay in an adapter; the core never imports the vendor SDK's types.
- **F4 Cost and limits** — rate limits, quotas and per-call cost of the external service are known and fit the expected volume.
- **F5 Async needs ops** — a queue or job has a dead-letter path, a failure event and a way to replay.

## G. Security by design (defer detail to `ranger-security-auditor`)
- **G1 Threat model** — what are we building, what can go wrong, what do we do about it; trust boundaries are drawn where data crosses them.
- **G2 Least privilege** — each component and credential gets only the access it needs; defaults fail closed.
- **G3 Complete mediation** — authorization is checked on every access to a protected resource, server-side, including tenant scope; not cached past its validity.
- **G4 Economy of mechanism** — reuse the platform's vetted auth, crypto and session handling; no home-made crypto or token formats.
- **G5 Secrets and personal data** — secrets come from the environment or a vault, never code or logs; personal data is minimized and its retention stated.

## H. Runtime and operations
- **H1 Config in the environment** — config that varies per deploy lives outside the code; the same build runs in every environment.
- **H2 Stateless, disposable processes** — state goes to backing services; processes start fast and shut down gracefully, so they can scale out and restart safely.
- **H3 Dev/prod parity** — the same backing service types in every environment; no "works only with the local fake".
- **H4 Observable** — the new path emits structured events, traces across boundaries and the metrics its SLO needs (`observability` skill); someone can tell it is broken before users do.
- **H5 Safe rollout** — feature flag, canary or staged release for risky changes, with a rollback that does not need a new build.

## I. Patterns and abstractions
- **I1 Pattern names a force** — use a design pattern (Strategy, Adapter, Facade, Observer, Factory…) only when the plan can name the variation or decoupling it buys today; a pattern with one implementation and no second in sight is speculative generality.
- **I2 Rule of three** — abstract after the third real duplication, not the first; wrong abstraction costs more than duplication.
- **I3 Framework at arm's length** — a new framework or library is wrapped where it touches the domain, its maintenance and license are checked, and leaving it is possible.
- **I4 Fitness function** — a new architectural rule (layering, no cycles, latency budget, bundle size) comes with an automated check (architecture test, lint rule, CI budget) so it survives the next change.

## J. Debated — do not raise as a blocker by itself
- Micro-rules of Clean Code (function length, argument count, comments) — code-level and contested; that is the code reviewer's call, and only with a concrete readability cost.
- Strict layered "Clean Architecture" in small apps or scripts — the dependency rule (B3) holds; the full ring of layers often does not pay off.
- Microservices vs monolith, CQRS, event sourcing — context-dependent; judge by B7 and A2, not by fashion.
- Anemic vs rich domain model, DRY at all costs, coverage percentages — raise only with a concrete cost in this plan.

## Sources
- Robert C. Martin, *Clean Architecture* (2017); *Clean Code*, 2nd ed. (2025); SOLID papers (2000).
- Alistair Cockburn, "Hexagonal Architecture (Ports and Adapters)" (2005).
- David L. Parnas, "On the Criteria To Be Used in Decomposing Systems into Modules" (CACM, 1972); Stevens, Myers & Constantine, "Structured Design" (1974).
- John Ousterhout, *A Philosophy of Software Design*, 2nd ed. (2021).
- Gamma, Helm, Johnson & Vlissides, *Design Patterns* (1994); Martin Fowler, *Refactoring*, 2nd ed. (2018).
- Eric Evans, *Domain-Driven Design* (2003); Vaughn Vernon, *Implementing DDD* (2013).
- Richards & Ford, *Fundamentals of Software Architecture*, 2nd ed. (2025); Ford, Parsons, Kua & Sadalage, *Building Evolutionary Architectures*, 2nd ed. (2022).
- ISO/IEC 25010:2023 product quality model; Michael Nygard, "Documenting Architecture Decisions" (2011).
- Michael Nygard, *Release It!*, 2nd ed. (2018); Peter Deutsch et al., fallacies of distributed computing.
- Sam Newman, *Building Microservices*, 2nd ed. (2021); Pramod Sadalage & Scott Ambler, *Refactoring Databases* (2006).
- RFC 9457 Problem Details for HTTP APIs (2023); Google API Improvement Proposals (aip.dev); Hyrum Wright, Hyrum's law.
- Saltzer & Schroeder, "The Protection of Information in Computer Systems" (1975); OWASP Top 10:2025 A06 Insecure Design; Adam Shostack, *Threat Modeling* (2014).
- The Twelve-Factor App (12factor.net, open source since 2024); Google, *Site Reliability Engineering* (2016); OpenTelemetry.
- AWS Well-Architected Framework (six pillars).
