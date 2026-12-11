# Task <id>: <one-line title>

<!-- One task = one feature request, given word for word to both sides. Keep it in the
     project's own words, as a product owner would write it. A task on a private codebase
     stays in that codebase (for example in a `benchmark/` folder there); only its id and
     the scores come here. -->

**Codebase:** <repository> at commit `<sha>` (<n> tests green at that commit)
**Touches:** about <n> files; sensitive points: <auth, personal data, money, ...>

## Request (identical for both sides)

<the request>

## Done when

- <tests that must exist and pass, the exact command>
- <what must not happen: no migrations, no deploy, ...>

## Traps the blind reviewer should probe

<!-- Write these BEFORE the round and do not show them to either side. They are the
     edge cases a good change must handle: thresholds against the real range of the data,
     personal data in free text, scope checks, wiring in production. -->

- <trap 1>
- <trap 2>
