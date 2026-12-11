# Task 1 acceptance record (00043)

Commit 7d17314 (`test(run-agoge): split oversized snapshot test modules by topic (00043 T2)`)
split the oversized snapshot test modules but its message carried only a
subject line, not the counts and wall time task 1 required. Recorded here
instead of rewriting that commit, which is not the latest commit and already
has commits layered on top of it.

- Collected before split: 302 tests, saved in the local file
  `docs/dev/tmp/00043-collected-before.txt`.
- After split: 139 passed, 2 skipped, wall time 61s (five snapshot modules).

On 2026-12-11, the current full suite collected 302 tests. The function names
and parameter IDs match the saved pre-split list. The five snapshot test
modules have 606, 540, 568, 721, and 504 lines. Release checks passed.
The full suite took 55.75 s, with 300 passed and 2 skipped because the
filesystem rejects non-UTF-8 names.

The batch triage accepted this note as the record in place of counts in the
split commit message. Historical pre-split pass/skip counts and wall time
were not recorded. The 61 s run covers only the five snapshot modules.
