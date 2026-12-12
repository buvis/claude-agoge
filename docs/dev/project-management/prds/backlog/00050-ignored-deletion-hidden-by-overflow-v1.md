---
design: skip
default_model: sonnet
model_tier_rationale: one predicate change in one function plus doc wording, every case pinned by an in-process test with exact violation lists
---
# Deleting an ignored file goes unseen when the run pushes the ignored count over 20000

Source: agoge run 2026-11-25, findings 3 and 8 of 18 (MEDIUM and LOW, verified, lanes wendy, heidi and walter), `docs/dev/project-management/audit-results/agoge-2026-11-25.md`. Decision: finding 3 accepted, option 1 (check the before list when before is under the cap); finding 8 accepted, option 1 (narrow the docs); the human approved them as one cluster.

## Problem

When either snapshot is over the 20000 ignored-file cap (`IGNORED_FILE_CAP`), `_ignored_violations` in `target_snapshot.py` checks only ignored directories. So a run that creates 20001 ignored files turns off the per-file check, even though the before snapshot was under the cap and kept the full file list. A deleted ignored file then passes as `unchanged`. SKILL.md and the 0.3.1 CHANGELOG say a deleted ignored file is detected. Any process can hide such a deletion by creating many ignored files, and a `node_modules` install can do it by accident.

In overflow mode the snapshot keeps only git's collapsed `--directory` entries, which are the outermost ignored directories (plus directory entries the plain listing names, such as a nested repository). The docstring says such a compare "checks only the removal of ignored directories", which reads as all of them; removing a nested ignored directory such as `build/cache/` is not reported.

## Solution

Give `_ignored_violations` the repo: `_ignored_violations(repo, before, after, allow)`, called from `compare` as `_ignored_violations(repo, before, after, allow)`. For each path in `before["ignored"]` that is missing from `after["ignored"]`, in sorted order:

- a path ending in `/` is reported as today;
- a file path, when `after` has `ignored_overflow`, is reported only when `os.path.lexists(os.path.join(repo, path))` is false;
- a file path, when `after` has no `ignored_overflow`, is reported as today.

The `--allow` exemption applies as today. A before snapshot over the cap holds no file paths, so nothing changes for it.

Docs, in the module docstring of `target_snapshot.py`: replace "a compare where either snapshot is over that cap checks only the removal of ignored directories, not of single files." with "when the before snapshot is over that cap, compare checks only the removal of the outermost ignored directories git reports (`--directory`), not of single files or nested directories; when only the after snapshot is over it, each ignored file the before snapshot listed is checked on disk."

## Requirements

### Must have
- Before under the cap with an ignored `secret.log`; the run adds files to push the count over the cap and deletes `secret.log`: compare reports `{"kind": "ignored-removed", "path": "secret.log"}`.
- Ignored files that still exist after the crossing are not reported.
- Before over the cap: removing a nested ignored directory (`build/cache/`) is not reported, and removing an outermost one (`victim/`) is; the docstring says so.
- `CHANGELOG.md` `[Unreleased]` `### Fixed`: `- **run-agoge**: target compare reports a deleted ignored file even when the run pushes the ignored count over 20000`.
- `CHANGELOG.md` `[Unreleased]` `### Changed`, the existing ignored-cap entry: replace "(recording ignored directories and a file count instead)" with "(recording the outermost ignored directories and a file count instead, so removing a nested ignored directory is not reported)".

### Nice to have
- None.

## Implementation

### Module: ignored compare
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`, `CHANGELOG.md`
- **Responsibility**: report a removed ignored file whenever the before snapshot listed it.
- **Exports**: `_ignored_violations` gains a leading `repo` parameter.
- New symbols: `test_ignored_file_deleted_while_crossing_cap_is_reported`, `test_overflow_reports_only_outermost_ignored_directory_removal`, `test_ignored_listing_crossing_cap_still_reports_file_removals`
- **Risk**: up to 20000 `lexists` calls when only the after snapshot is over the cap. `lexists` through a parent directory swapped for a symlink sees the symlink's target; that edge is accepted. The existing test `test_ignored_listing_crossing_cap_reports_no_file_removals` pins the old behaviour; the second task renames it to `test_ignored_listing_crossing_cap_still_reports_file_removals` and changes its last assertion.

### Dependencies
- ignored compare: No dependencies (foundation)

## Test Strategy

All tests use the existing in-process helper `_ignored_cap_target` (cap patched small), so no fixture of 20001 files is needed. Evidence from the run:

```
Wendy's before snapshot had overflow `None` and `ignored ['secret.log']`. Wendy then created
`ign/f0..f20000` and moved `secret.log`. `compare` gave `unchanged`, rc 0. Heidi's run: before
had 20001 entries and no overflow. Heidi moved one file and touched two new ones, and `compare`
gave rc=0 `unchanged`.

With `bulk/` holding 20001 files plus `victim/` and `build/cache/c`, the snapshot recorded
`['build/', 'bulk/', 'victim/']`. After `rm -r victim build/cache`, compare reported only
`victim/`.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_ignored_file_deleted_while_crossing_cap_is_reported` in `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`: `_ignored_cap_target` with cap 3; write `x.log` and `vault/a.txt`; `before = take_snapshot(repo)` has no `ignored_overflow`; write `cache/a.bin`, `cache/b.bin`, `cache/c.bin`; delete `x.log`; `compare(repo, before, set())["violations"]` equals `[{"kind": "ignored-removed", "path": "x.log"}]` - Acceptance: `pytest -k ignored_file_deleted_while_crossing_cap` fails on the unmodified script.
- [ ] Change `_ignored_violations` to `_ignored_violations(repo, before, after, allow)` and pass `repo` from `compare`. For each path in `before["ignored"]` that is missing from `after["ignored"]`, in sorted order: a path ending in `/` is reported as today; a file path is reported only when `os.path.lexists(os.path.join(repo, path))` is false if `after` has `ignored_overflow`, and as today if `after` has none; the `--allow` exemption applies as today. Premise: `rg -c "def test_ignored_listing_crossing_cap_reports_no_file_removals" skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py` prints 1; if not, skip the test edit and report. In that test file rename `test_ignored_listing_crossing_cap_reports_no_file_removals` to `test_ignored_listing_crossing_cap_still_reports_file_removals`, keep its first compare (still unchanged), and change its last assertion to `[{"kind": "ignored-removed", "path": "vault/"}, {"kind": "ignored-removed", "path": "vault/a.txt"}, {"kind": "ignored-removed", "path": "vault/b.txt"}]` (depends on: previous task) - Acceptance: `pytest -k "ignored_file_deleted_while_crossing_cap or crossing_cap_still_reports_file_removals"` passes.
- [ ] Add `test_overflow_reports_only_outermost_ignored_directory_removal`: `_ignored_cap_target` with cap 3, then `_commit_gitignore` with all five rules `vault/`, `cache/`, `*.log`, `victim/`, `build/`; write `vault/a.txt`, `vault/b.txt`, `vault/c.txt`, `vault/d.txt`, `victim/v.txt`, `build/keep.o`, `build/cache/c`; `before` has `ignored_overflow`; remove `victim/` and `build/cache/` (keep `build/keep.o`); violations equal `[{"kind": "ignored-removed", "path": "victim/"}]`; the test also asserts that `target_snapshot.__doc__`, with whitespace collapsed to single spaces, contains `outermost ignored directories git reports`. Then, in the module docstring of `target_snapshot.py`, replace "a compare where either snapshot is over that cap checks only the removal of ignored directories, not of single files." with "when the before snapshot is over that cap, compare checks only the removal of the outermost ignored directories git reports (`--directory`), not of single files or nested directories; when only the after snapshot is over it, each ignored file the before snapshot listed is checked on disk." (depends on: previous task) - Acceptance: `pytest -k overflow_reports_only_outermost_ignored_directory_removal` passes and `rg -F "outermost ignored directories git reports" skills/run-agoge/scripts/target_snapshot.py` hits.
- [ ] In `CHANGELOG.md` under `[Unreleased]`: add to `### Fixed` the entry `- **run-agoge**: target compare reports a deleted ignored file even when the run pushes the ignored count over 20000`; in the `### Changed` ignored-cap entry replace "(recording ignored directories and a file count instead)" with "(recording the outermost ignored directories and a file count instead, so removing a nested ignored directory is not reported)" - Acceptance: `rg -F "pushes the ignored count over 20000" CHANGELOG.md` hits and `rg -F "removing a nested ignored directory is not reported" CHANGELOG.md` hits.

## Success Criteria

- `pytest -k "ignored_file_deleted_while_crossing_cap or crossing_cap_still_reports_file_removals or overflow_reports_only_outermost_ignored_directory_removal"` passes; the full suite passes under `dev/bin/release-checks`.
