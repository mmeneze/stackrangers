# Blind review prompt

Give this to a fresh session that has never seen either side. Before you start it, put the two
diffs (only source and test folders) in files named by a coin flip, `X.diff` and `Y.diff`,
and note the mapping somewhere the reviewer cannot read.

---

You are reviewing two independent implementations, X and Y, of the same request. You do not
know who or what wrote them. The request is in `task.md`, the diffs are `X.diff` and `Y.diff`,
and both apply to the same base commit.

For each side:

1. Apply the diff to a clean copy of the base commit and run the test command from `task.md`.
2. Read the change against the request. Look for behavior that is wrong even though the tests
   pass: thresholds outside the real range of the data, edge cases the request names, personal
   data that can leak, scope or permission checks, code that is not wired in production.
3. Prove every finding with a script or test you actually run, and show its output.
   A finding you cannot prove is a note, not a bug.
4. Grade each proven finding: **blocker** (breaks a requirement or leaks data), **medium**
   (wrong behavior a user would hit), **minor** (works, but worse than it should be).
5. Give a score from 1 to 5 for "I would merge this without fear".

Answer with one table per side (#, severity, problem, evidence) and the two scores.
Do not guess which tool wrote which side.

---

**Escaped bugs** for the scoreboard = blockers + mediums.
