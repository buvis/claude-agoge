---
design: skip
default_model: sonnet
model_tier_rationale: one dirs[:] prune with an exact exception, pinned by a walk-recording test
---
# The git-dir walk enters the object store and other directories it never checks

Source: agoge run 2026-11-25, finding 17 of 18 (LOW, verified, lane peggy), `docs/dev/project-management/audit-results/agoge-2026-11-25.md`. Decision: accepted, option 2 (prune `dirs[:]` only). The other two costs in the finding (the ignored listing above the cap, and three `ls-files --stage` runs per repo) stay as they are. Also covers finding 16 of `agoge-2026-11-29.md` (each submodule level re-walks its descendants' git dirs), approved as one cluster on 2026-12-11.

## Problem

`_gitdir_files` in `target_snapshot.py` walks the whole common git dir with `os.walk`, then drops every path whose first component is in `GITDIR_UNCHECKED`. So it still lists every loose object under `objects/`, every ref file and every reflog before it throws them away. From 10k to 100k loose objects, walk entries went from 10293 to 100293 and snapshot time from 0.17 to 0.32 s.

## Solution

In `_gitdir_files`, when `root` is the common git dir itself, prune the walk before the per-entry loop: `dirs[:] = [d for d in dirs if d not in GITDIR_UNCHECKED or d == "worktrees"]`. `worktrees` stays walked because `_gitdir_files` fingerprints per-worktree state there (PRD 00053); where that PRD has not landed, walking it only keeps today's behaviour. A symlinked directory is never descended into by `os.walk`, so pruning does not change how symlinks are recorded. Fingerprints and violations do not change.

## Requirements

### Must have
- A snapshot never walks into `objects/`, `refs/`, `logs/`, `modules/` or `branches/` of the git dir.
- The `gitdir` map of a snapshot is the same as before the change: every existing test passes.
- `CHANGELOG.md` `[Unreleased]` `### Changed`: `- **run-agoge**: target snapshot no longer walks the git dir's object store, refs and logs, which it never checks, so its cost no longer grows with loose objects`.

### Nice to have
- None.

## Implementation

### Module: git-dir walk
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`, `CHANGELOG.md`
- **Responsibility**: walk only the git-dir directories that are fingerprinted.
- **Exports**: none
- New symbols: `test_gitdir_walk_does_not_descend_into_unchecked_directories`, `test_gitdir_walk_visits_each_directory_once_with_submodule`
- **Risk**: a directory dropped from `GITDIR_UNCHECKED` later must also stop being pruned; the prune reads the same set, so it follows.

### Dependencies
- git-dir walk: runs after PRD 00053 (linked worktree state) when both are in the backlog; no hard dependency.

## Test Strategy

The test wraps `os.walk` with `monkeypatch`: the wrapper calls the real `os.walk` with the same arguments, records each `root`, and yields the same `(root, dirs, files)` tuple, so the caller's `dirs[:]` prune reaches the real walk. Evidence from the run:

```
From 10k to 100k loose objects: walk entries went from 10293 to 100293, and snapshot from
0.17 to 0.32 s.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_gitdir_walk_does_not_descend_into_unchecked_directories` in `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`: copy `template_target`; write 20 files under `.git/objects/zz/`; record walked roots as in the Test Strategy; `_snap`; no recorded root equals or lies under `<target>/.git/objects`, `<target>/.git/refs` or `<target>/.git/logs` (compare with `os.path.realpath` on both sides) - Acceptance: `pytest -k gitdir_walk_does_not_descend_into_unchecked_directories` fails on the unmodified script.
- [ ] In `_gitdir_files`, prune `dirs[:]` at the top of the git dir as written in the Solution (depends on: previous task) - Acceptance: `pytest -k gitdir_walk_does_not_descend_into_unchecked_directories` passes and `pytest skills/run-agoge/scripts/test_target_snapshot_repo_state.py` passes.
- [ ] Add `test_gitdir_walk_visits_each_directory_once_with_submodule` in `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`, for `agoge-2026-11-29.md` finding 16 (an ancestor re-walks every descendant's git dir): copy `template_target_with_submodule`; record walked roots as in the Test Strategy, as `os.path.realpath` values; `_snap`; the recorded list has no duplicate (the submodule's own git dir, `<target>/.git/modules/sub`, is walked once, by the submodule's snapshot, and not again from the parent) (depends on: the prune task) - Acceptance: `pytest -k gitdir_walk_visits_each_directory_once_with_submodule` passes with the prune and fails when the prune line is removed.
- [ ] Add the `CHANGELOG.md` entry under `[Unreleased]` `### Changed` as written in Requirements - Acceptance: `rg -F "no longer walks the git dir's object store" CHANGELOG.md` hits.

## Success Criteria

- `pytest -k gitdir_walk_does_not_descend_into_unchecked_directories` passes; the full suite passes under `dev/bin/release-checks`.
