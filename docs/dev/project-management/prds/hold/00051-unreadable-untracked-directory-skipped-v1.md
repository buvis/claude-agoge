---
design: skip
default_model: sonnet
model_tier_rationale: one stderr check with an exact message and a one-line locale pin, both pinned by tests with exact stderr lines
---
# An untracked directory git cannot open is skipped silently, and edits inside it pass

Source: agoge run 2026-11-25, findings 4 and 13 of 18 (MEDIUM and LOW, verified, lanes walter and wendy), `docs/dev/project-management/audit-results/agoge-2026-11-25.md`. Decision: finding 4 accepted, option 1 (fail on git's directory warning); finding 13 accepted, option 1 (finding 4's fix, reword the entry); the human approved them as one cluster.

## Problem

The `target_snapshot.py` docstring says an unreadable untracked file fails closed (exit 2). For an untracked directory at mode 000, `git ls-files --others` prints `warning: could not open directory 'lockd/': Permission denied` to stderr and exits 0. `_run_git` drops that stderr, so the directory and its files are never recorded, and edits inside it pass `compare` as `unchanged`. A lane, or a private directory of the user, can hide writes from the integrity check.

The same warning, with `File name too long`, hides an untracked file deeper than the system path limit (on macOS a path of about 1100 directories). The `[Unreleased]` CHANGELOG says such paths are "fingerprinted"; they are not, and the only test proves no `RecursionError`, not fingerprinting.

## Solution

1. `_base_env()` adds `LC_ALL=C` to the environment of every git call, so git's messages are in English whatever the caller's locale. Say so in its docstring.
2. `_snapshot_untracked` reads the stderr of its `ls-files --others --exclude-standard -z` call. For the first stderr line (decoded with `os.fsdecode`) that matches `^warning: could not open directory '(.*)': (.*)$`, it raises `Fail(f"cannot read {dir}: {reason}")`, where `dir` and `reason` are the two groups. Other stderr lines are ignored, as today. The ignored listings are not changed.
3. Module docstring: after the sentence about unreadable untracked files, add "An untracked directory git cannot open (unreadable, or a path longer than the system allows) also makes `snapshot` and `compare` exit 2."

A repo that holds such a directory can no longer be snapshotted. That is the intended fail-closed behaviour.

## Requirements

### Must have
- An untracked directory `lockd/` at mode 000 makes `snapshot` and `compare` exit 2 with the one stderr line `target_snapshot: cannot read lockd/: Permission denied`.
- An untracked file deeper than the system path limit makes `snapshot` exit 2 with one stderr line that starts `target_snapshot: cannot read d/` and ends `: File name too long`.
- `CHANGELOG.md` `[Unreleased]` `### Fixed`: `- **run-agoge**: target snapshot and compare exit 2 naming an untracked directory git cannot open (unreadable, or a path too long for the system), instead of silently leaving its files unchecked`.
- `CHANGELOG.md` `[Unreleased]` `### Fixed`, the existing deep-path entry: replace "fingerprints paths more than 1000 directories deep and checks" with "no longer crashes on paths more than 1000 directories deep, and checks".

### Nice to have
- None.

## Implementation

### Module: untracked listing
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_fingerprint.py`, `CHANGELOG.md`
- **Responsibility**: fail closed when git cannot list part of the untracked tree.
- **Exports**: none
- New symbols: `test_unreadable_untracked_directory_fails_closed`, `test_untracked_file_beyond_path_limit_fails_closed`
- **Risk**: the check depends on git's message text; `LC_ALL=C` pins the language, and a future git rewording would turn the tests red, not pass silently. `LC_ALL=C` also makes PRD 00048's red test pass on unmodified code, so PRD 00048 lands first.

### Dependencies
- untracked listing: depends on PRD 00048 (non-UTF-8 filter driver) landing first.

## Test Strategy

Both tests skip when `os.geteuid() == 0` (the first) and restore permissions in a `finally`. The deep tree is built with directory file descriptors (`os.mkdir("d", dir_fd=fd)` then `os.open("d", O_RDONLY | O_DIRECTORY, dir_fd=fd)`), because a full path past the limit cannot be passed to `mkdir`; the depth is `os.pathconf(target, "PC_PATH_MAX") // 2 + 50`, so it is past the limit on macOS and Linux. `shutil.rmtree` removes it afterwards (it walks with directory descriptors). Evidence from the run:

```
`mkdir lockd; echo original > lockd/f; echo keep > lockd/g; chmod 000 lockd`. `snapshot` gave
rc=0 with `untracked []`. Then a chmod open, `TAMPERED > lockd/f`, `rm lockd/g`, chmod back.
`compare` gave `unchanged`, rc=0. Control: an unreadable untracked file gives
`cannot read u5: permission denied`, rc=2.

For an untracked `d/`x1100 `/f`, snapshot gave rc 0 and `untracked []`. Edit `f`, and compare
gives `unchanged`. At depth 480 the file is listed.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_unreadable_untracked_directory_fails_closed` in `skills/run-agoge/scripts/test_target_snapshot_fingerprint.py`: skip when `os.geteuid() == 0`; copy `template_target`; make untracked `lockd/f` and `lockd/g`; take the before with `_snap`; `chmod 000 lockd`; `snapshot` and `compare` through `_run` each exit 2 with the one stderr line `target_snapshot: cannot read lockd/: Permission denied`; restore mode 700 in a `finally`; the test also asserts that `target_snapshot.__doc__`, with whitespace collapsed to single spaces, contains `An untracked directory git cannot open` - Acceptance: `pytest -k unreadable_untracked_directory_fails_closed` fails on the unmodified script.
- [ ] In `_base_env()`, add `LC_ALL=C` to the environment of every git call and say so in its docstring. In `_snapshot_untracked`, read the stderr of its `ls-files --others --exclude-standard -z` call, decode it with `os.fsdecode`, and for the first line that matches `^warning: could not open directory '(.*)': (.*)$` raise `Fail(f"cannot read {dir}: {reason}")`, where `dir` and `reason` are the two groups; other stderr lines are ignored as today, and the ignored listings are not changed. In the module docstring, after the sentence about unreadable untracked files, add "An untracked directory git cannot open (unreadable, or a path longer than the system allows) also makes `snapshot` and `compare` exit 2." (depends on: previous task) - Acceptance: `pytest -k unreadable_untracked_directory_fails_closed` passes.
- [ ] Add `test_untracked_file_beyond_path_limit_fails_closed` in the same file: build `d/` repeated `os.pathconf(target, "PC_PATH_MAX") // 2 + 50` times with a file `f` at the bottom, using directory descriptors; `snapshot` exits 2 with one stderr line that starts with `target_snapshot: cannot read d/` and ends with `: File name too long`; remove the tree with `shutil.rmtree` in a `finally` (depends on: previous task) - Acceptance: `pytest -k untracked_file_beyond_path_limit_fails_closed` passes.
- [ ] In `CHANGELOG.md` under `[Unreleased]` `### Fixed`: add the entry `- **run-agoge**: target snapshot and compare exit 2 naming an untracked directory git cannot open (unreadable, or a path too long for the system), instead of silently leaving its files unchecked`; in the existing deep-path entry replace "fingerprints paths more than 1000 directories deep and checks" with "no longer crashes on paths more than 1000 directories deep, and checks" - Acceptance: `rg -F "untracked directory git cannot open" CHANGELOG.md` hits and `rg -F "no longer crashes on paths more than 1000 directories deep" CHANGELOG.md` hits.

## Success Criteria

- `pytest -k "unreadable_untracked_directory_fails_closed or untracked_file_beyond_path_limit_fails_closed"` passes; the full suite passes under `dev/bin/release-checks`.
