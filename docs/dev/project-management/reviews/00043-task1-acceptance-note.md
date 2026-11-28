# Task 1 acceptance record (00043)

Commit 7d17314 (`test(run-agoge): split oversized snapshot test modules by topic (00043 T2)`)
split the oversized snapshot test modules but its message carried only a
subject line, not the counts and wall time task 1 required. Recorded here
instead of rewriting that commit, which is not the latest commit and already
has commits layered on top of it.

- Collected before split: 293 tests.
- After split: 139 passed, 2 skipped, wall time 61s (five snapshot modules).
