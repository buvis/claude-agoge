---
design: skip
default_model: sonnet
model_tier_rationale: one name rule in one function, pinned by a test that uses real git
---
# A split-index repo fails the integrity check after a read-only git status

Source: agoge run 2026-11-29, finding 2 of 16 (MEDIUM, verified, lane heidi), `docs/dev/project-management/audit-results/agoge-2026-11-29.md`. Decision: accepted 2026-12-11, option 1 (skip top-level `sharedindex.*`).

## Problem

With `core.splitIndex=true`, git writes a new `sharedindex.<sha>` file into the git dir when it refreshes the index, and a read-only `git status` can do that. `_gitdir_files` in `target_snapshot.py` skips `index` by exact name through `GITDIR_UNCHECKED` but has no rule for `sharedindex.*`, so the new file reads as a `gitdir` violation. The index content is already compared through `ls-files --stage`, so the violation reports no real change. A lane's allowed `git status` then fails the whole run.

## Solution

In `_gitdir_files`, skip a path when it has no directory part and its name starts with `sharedindex.`, next to the existing `top in GITDIR_UNCHECKED` skip. Only top-level files match: `rel` has no `os.sep`.

## Requirements

### Must have
- A top-level `sharedindex.<sha>` file that appears in the git dir after the snapshot is not a violation.
- A `sharedindex.x` file in a subdirectory of the git dir is still fingerprinted.
- Every existing test passes.
- `CHANGELOG.md` `[Unreleased]` `### Fixed`: `- **run-agoge**: integrity check no longer fails a split-index repo because git wrote a shared index file during a read-only git status`.

### Nice to have
- None.

## Implementation

### Module: git-dir walk
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`, `CHANGELOG.md`
- **Responsibility**: ignore the shared-index files git rewrites on its own.
- **Exports**: none
- New symbols: `test_split_index_shared_file_is_not_gitdir_violation`
- **Risk**: other files that git rewrites on read (untracked cache, fsmonitor token) may need the same rule later; heidi saw none in 6 index configs.

### Dependencies
- git-dir walk: No dependencies (foundation). PRDs 00053 and 00055 edit the same function; the order does not matter.

## Test Strategy

The test uses real git, not a hand-made file, so it fails if git stops writing the file. Evidence from the run:

```
core.splitIndex=true, splitIndex.maxPercentChange=0. snapshot, touch b and d/c, git status --porcelain.
git dir gained sharedindex.e70154023876cb78ff30f2eb9fb4dad92385e67c.
compare rc=1 [{'kind': 'gitdir', 'path': 'sharedindex.e70154023876cb78ff30f2eb9fb4dad92385e67c', 'before': None, 'after': '7cc91b98...'}]
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_split_index_shared_file_is_not_gitdir_violation` in `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`: copy `template_target`; `_git` `config core.splitIndex true`; `_snap`; `_git` `update-index --split-index`; assert a file whose name starts with `sharedindex.` exists in `<target>/.git` (so the fixture cannot go inert); `_compare` returns code 0; then write `.git/info/sharedindex.x` and `_compare` again: it returns code 1 with a `gitdir` violation whose path is `info/sharedindex.x`, because only a top-level file is skipped - Acceptance: `pytest -k split_index_shared_file_is_not_gitdir_violation` fails on the unmodified script.
- [ ] In `_gitdir_files`, skip a `rel` that has no `os.sep` and starts with `sharedindex.`, next to the existing `top in GITDIR_UNCHECKED` skip (depends on: previous task) - Acceptance: `pytest -k split_index_shared_file_is_not_gitdir_violation` passes and `pytest skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py` passes.
- [ ] Add to `CHANGELOG.md` under `[Unreleased]` `### Fixed` the entry `- **run-agoge**: integrity check no longer fails a split-index repo because git wrote a shared index file during a read-only git status` - Acceptance: `rg -F "shared index file during a read-only git status" CHANGELOG.md` hits.

## Success Criteria

- `pytest -k split_index_shared_file_is_not_gitdir_violation` passes; the full suite passes under `dev/bin/release-checks`.
