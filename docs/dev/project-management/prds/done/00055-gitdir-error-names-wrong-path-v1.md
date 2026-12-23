---
design: skip
default_model: sonnet
model_tier_rationale: one re-raise with an exact message, pinned by a test with the exact stderr line
---
# The error for an unreadable git-dir file names a path that looks like a work-tree file

Source: agoge run 2026-11-25, finding 14 of 18 (LOW, verified, lane wendy), `docs/dev/project-management/audit-results/agoge-2026-11-25.md`. Decision: accepted, option 1 (re-raise as `cannot read .git/<rel>`).

## Problem

For `.git/hooks/locked` at mode 000, `snapshot` and `compare` print `target_snapshot: cannot read hooks/locked: permission denied`. That reads like `<repo>/hooks/locked`, so the operator looks in the wrong place. `_gitdir_files` in `target_snapshot.py` has an "in the git dir" error branch, but it never runs: `_fingerprint` raises its own `Fail` first, with the path relative to the git dir.

## Solution

In `_gitdir_files`, name the file by its path from the repo root: `shown = os.path.join(os.path.relpath(os.path.realpath(git_dir), repo), rel)`. For the usual layout that is `.git/<rel>`; for a submodule or a linked worktree it starts with `../`, which still cannot be mistaken for a work-tree file.

- A `Fail` from `_fingerprint(git_dir, rel)` is re-raised as `Fail(f"cannot read {shown}: permission denied")`.
- The existing `except OSError` branch raises `Fail(f"cannot read {shown}: {exc.strerror}")` in place of `cannot read {rel} in the git dir: ...`.

## Requirements

### Must have
- `.git/hooks/locked` at mode 000 makes `snapshot` exit 2 with the one stderr line `target_snapshot: cannot read .git/hooks/locked: permission denied`, and `compare` (before taken while it was readable) exits 2 with the same line.
- `test_unreadable_git_dir_file_names_the_file` still passes.
- `CHANGELOG.md` `[Unreleased]` `### Fixed`: `- **run-agoge**: target snapshot names an unreadable file in the git dir by its path from the repo, such as .git/hooks/locked, not by a path that looks like a work-tree file`.

### Nice to have
- None.

## Implementation

### Module: git-dir walk
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`, `CHANGELOG.md`
- **Responsibility**: name an unreadable git-dir file where the operator can find it.
- **Exports**: none
- New symbols: `test_unreadable_git_dir_file_error_names_path_from_repo`
- **Risk**: none of note; only the message text changes.

### Dependencies
- git-dir walk: No dependencies (foundation)

## Test Strategy

Skip when `os.geteuid() == 0`; restore mode 600 in a `finally`. Evidence from the run:

```
`.git/hooks/locked` at mode 000 gave `target_snapshot: cannot read hooks/locked: permission denied`,
rc 2, for both snapshot and compare.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_unreadable_git_dir_file_error_names_path_from_repo` in `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`: skip when `os.geteuid() == 0`; copy `template_target`; write `.git/hooks/locked`; `_snap` the before; `chmod 000` it; `snapshot` and `compare` through `_run` each exit 2 with the one stderr line `target_snapshot: cannot read .git/hooks/locked: permission denied`; restore mode 600 in a `finally` - Acceptance: `pytest -k unreadable_git_dir_file_error_names_path_from_repo` fails on the unmodified script.
- [ ] In `_gitdir_files`, name the file by its path from the repo root: `shown = os.path.join(os.path.relpath(os.path.realpath(git_dir), repo), rel)`. Re-raise a `Fail` from `_fingerprint(git_dir, rel)` as `Fail(f"cannot read {shown}: permission denied")`, and make the existing `except OSError` branch raise `Fail(f"cannot read {shown}: {exc.strerror}")` in place of `cannot read {rel} in the git dir: ...` (depends on: previous task) - Acceptance: `pytest -k "unreadable_git_dir_file_error_names_path_from_repo or unreadable_git_dir_file_names_the_file"` passes.
- [ ] Add to `CHANGELOG.md` under `[Unreleased]` `### Fixed` the entry `- **run-agoge**: target snapshot names an unreadable file in the git dir by its path from the repo, such as .git/hooks/locked, not by a path that looks like a work-tree file` - Acceptance: `rg -F "names an unreadable file in the git dir by its path from the repo" CHANGELOG.md` hits.

## Success Criteria

- `pytest -k unreadable_git_dir_file_error_names_path_from_repo` passes; the full suite passes under `dev/bin/release-checks`.
