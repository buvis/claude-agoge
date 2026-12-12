---
design: skip
default_model: sonnet
model_tier_rationale: reuses one existing helper at two exact sites, pinned by a test with real git
---
# Snapshot follows a symlinked parent directory into a repo outside the target

Source: agoge run 2026-11-29, finding 9 of 16 (LOW, verified, lane trudy), `docs/dev/project-management/audit-results/agoge-2026-11-29.md`. Decision: accepted 2026-12-11, option 1 (skip a submodule whose path leaves the repo).

## Problem

A gitlink path such as `a/sub1` can sit under a directory `a` that is a symlink to somewhere outside the repo. `_snapshot_submodules` in `target_snapshot.py` follows it, snapshots the outside repo as a submodule (including its untracked files, git dir and a sha256 of an outside file), and records it as `submodules: ['a/sub1']`. Plain `git status` shows ` D a/sub1` and `?? a`. A change out there then shows up as a `submodule` violation that the target never made. Nothing executes and nothing is written.

## Solution

In `_snapshot_submodules` and in `_submodule_filter_overrides`, skip a gitlink whose parent directory path is external: when `_external_symlink_dir(repo, os.path.dirname(rel))` is true, where `rel` is the decoded gitlink path, `continue` before the `.git` existence check. `_external_symlink_dir` already does this check for untracked files. A gitlink that is itself a symlink is not touched: git already fails that case closed.

## Requirements

### Must have
- A gitlink under a directory symlinked outside the repo is not recorded in `submodules`, and a change in the outside repo is not a violation.
- A normal submodule is still recorded: every existing submodule test passes.
- `CHANGELOG.md` `[Unreleased]` `### Fixed`: `- **run-agoge**: target snapshot no longer follows a symlinked parent directory into a repository outside the target`.

### Nice to have
- None.

## Implementation

### Module: submodule snapshot
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_repo_state.py`, `CHANGELOG.md`
- **Responsibility**: keep the snapshot inside the target.
- **Exports**: none
- New symbols: `test_gitlink_under_external_symlink_is_not_snapshotted`
- **Risk**: skipping is quieter than failing, so a hostile layout goes unremarked; the plain `git status` of the target already shows the path as deleted. A setup that symlinks a parent of a submodule on purpose is no longer tracked (rare).

### Dependencies
- submodule snapshot: No dependencies (foundation)

## Test Strategy

The test builds the layout with real git: a gitlink is added to the index by hand, so no work tree path `a` is ever created inside the repo before the symlink. Evidence from the run:

```
bash bin/p6.sh: plain `git status` showed " D a/sub1" and "?? a". The product exited 0, and the snapshot
recorded submodules: ['a/sub1'], with repo /private/tmp/.../symsub2/a/sub1, untracked
['outside-untracked.txt'] and a sha256 of that outside file.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_gitlink_under_external_symlink_is_not_snapshotted` in `skills/run-agoge/scripts/test_target_snapshot_repo_state.py`: copy `template_target`; create `outside/sub1` under `tmp_path`, `_git` `init`, set `user.name` and `user.email`, commit one file; `_git` `update-index --add --cacheinfo 160000,<outside HEAD sha>,a/sub1` in the target and commit; `os.symlink(outside, target / "a")`; `_snap`; the snapshot JSON `submodules` is `{}`; write `outside/sub1/new.txt`; `_compare` returns code 0 or a report with no violation of kind `submodule` (the symlink `a` itself may show as untracked) - Acceptance: `pytest -k gitlink_under_external_symlink_is_not_snapshotted` fails on the unmodified script.
- [ ] In `_snapshot_submodules` and `_submodule_filter_overrides`, skip the gitlink as written in the Solution (depends on: previous task) - Acceptance: `pytest -k gitlink_under_external_symlink_is_not_snapshotted` passes and `pytest skills/run-agoge/scripts/test_target_snapshot_repo_state.py` passes.
- [ ] Add the `CHANGELOG.md` entry under `[Unreleased]` `### Fixed` as written in Requirements - Acceptance: `rg -F "no longer follows a symlinked parent directory into a repository outside the target" CHANGELOG.md` hits.

## Success Criteria

- `pytest -k gitlink_under_external_symlink_is_not_snapshotted` passes; the full suite passes under `dev/bin/release-checks`.
