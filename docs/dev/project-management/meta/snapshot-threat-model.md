# Snapshot guard threat model

Written 2026-12-11 after the evolution assessment found that most project effort goes into `target_snapshot.py` edge cases (219 of 436 commits in 12 months).

## Purpose

`target_snapshot.py` proves that a run left the target as found. It is the mechanical half of a two-layer defence; the scratch contract in the prompts is the other half.

## In scope (must detect or fail closed with exit 2)

- Accidental writes by a specialist: tracked, untracked, ignored files, refs, index, hooks, config, worktree HEAD.
- A hostile target repo that makes the check itself run its programs (filter, fsmonitor, gpg, hooks). The check must never execute target-configured programs.
- A corrupted or hand-edited snapshot file must not read as "unchanged".
- Any unexpected error maps to exit 2, never 1.

## Out of scope (accept the gap, document it)

- A concurrent adversary racing the master in the microseconds between a check and its use (swapped symlinks, directories moved mid-run). The lanes are our own agents on a repo we own.
- Cost on repos with gigabytes of LFS objects or 100k+ loose objects. Measure first; fix only when a real run is slow.
- Exotic layouts: a gitlink under a symlinked parent that points outside the repo.
- The PRD allocator's rename and symlink races. It writes only into scratch repos.

## Rule for new work

A snapshot or allocator PRD enters the backlog only if it names an in-scope threat or a false statement in the CHANGELOG or docs. A PRD that needs an out-of-scope race or layout goes to `prds/hold/`.

## Triage of backlog 00048-00065 (2026-12-11)

Held (out of scope): 00054 LFS read cost, 00057 git-dir walk cost, 00058 and 00061 allocator races, 00063 symlinked-parent gitlink.
Kept (in scope): 00048-00053, 00055, 00056, 00059, 00060, 00062, 00064, 00065.
Move a held PRD back to `prds/backlog/` when a real run shows the problem.
