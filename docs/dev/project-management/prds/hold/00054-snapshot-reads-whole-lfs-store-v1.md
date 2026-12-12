---
design: skip
default_model: sonnet
model_tier_rationale: one new fingerprint branch with an exact format, pinned by a call-recording test and a compare test
---
# Every snapshot reads the whole Git LFS object store

Source: agoge run 2026-11-25, finding 7 of 18 (MEDIUM, verified, lane peggy), `docs/dev/project-management/audit-results/agoge-2026-11-25.md`. Decision: accepted, option 1 (size and mtime for `lfs/` and `annex/`).

## Problem

`_gitdir_files` in `target_snapshot.py` fingerprints every file under `.git/lfs/objects` and reads each one in full, up to 64 MiB, then samples above that. A repo with gigabytes of LFS objects costs gigabytes of reads on each of the three or more snapshots in one agoge run. The cost is linear, about one byte read for each byte stored. PRDs 00024-00040 fixed the memory cost of these reads, not the reads.

## Solution

Add the module constant `GITDIR_STAT_ONLY = frozenset({"lfs", "annex"})`. In `_gitdir_files`, for a path whose first component is in `GITDIR_STAT_ONLY` and whose `os.lstat` shows a regular file, the fingerprint is `f"stat:{st.st_size}:{st.st_mtime_ns}"` and the file is not opened. Any other file type there (symlink, directory symlink, fifo) goes through `_fingerprint` as today. An `OSError` from that `lstat` goes to the existing `except OSError` branch. LFS and annex objects are named by their content hash, so a rewrite that keeps both size and mtime is not a realistic change.

Module docstring: add "Files under the git dir's `lfs/` and `annex/` are fingerprinted by size and modification time only, so a rewrite that keeps both is not detected."

## Requirements

### Must have
- A regular file under `.git/lfs/` or `.git/annex/` is recorded in `gitdir` as `stat:<size>:<mtime_ns>` and `_fingerprint` is never called for it.
- A size change of such a file is a `gitdir` violation for its path.
- `CHANGELOG.md` `[Unreleased]` `### Changed`: `- **run-agoge**: target snapshot fingerprints the Git LFS and git-annex object stores in the git dir by size and modification time, so it no longer reads their contents; a rewrite that keeps both is not detected`.

### Nice to have
- None.

## Implementation

### Module: git-dir walk
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`, `CHANGELOG.md`
- **Responsibility**: keep the git-dir fingerprint cost independent of the size of content-addressed object stores.
- **Exports**: new module constant `GITDIR_STAT_ONLY`.
- New symbols: `test_lfs_and_annex_files_fingerprinted_by_size_and_mtime`, `test_lfs_object_size_change_is_gitdir_violation`, `GITDIR_STAT_ONLY`
- **Risk**: a third fingerprint format to maintain; a same-size, same-mtime rewrite inside the store goes unseen.

### Dependencies
- git-dir walk: No dependencies (foundation)

## Test Strategy

The first test wraps `target_snapshot._fingerprint` with `monkeypatch` to record each `path` argument, then calls the real one; `_snap` runs in process, so the wrapper sees every call. Evidence from the run (no budget is stated, so these are measurements only):

```
For 8 objects of 60 MiB: `bytes_read: 503343508`. For 16: `bytes_read: 1006659988`.
That is linear, about one byte read per byte stored. 8272b8e read the same bytes; the PRDs
fixed memory (85 to 29 MiB) but not the reads.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_lfs_and_annex_files_fingerprinted_by_size_and_mtime` in `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`: copy `template_target`; write 4096 bytes to `.git/lfs/objects/aa/bb/` plus a 64-hex-character name, and to `.git/annex/objects/x1`; record `_fingerprint` calls as in the Test Strategy; `_snap`; each file's `gitdir` entry equals `stat:<st_size>:<st_mtime_ns>` from its `os.lstat`, and no recorded path starts with `lfs/` or `annex/` - Acceptance: `pytest -k lfs_and_annex_files_fingerprinted_by_size_and_mtime` fails on the unmodified script.
- [ ] Add `GITDIR_STAT_ONLY` and the stat-only branch in `_gitdir_files` as written in the Solution, plus the docstring sentence (depends on: previous task) - Acceptance: `pytest -k lfs_and_annex_files_fingerprinted_by_size_and_mtime` passes.
- [ ] Add `test_lfs_object_size_change_is_gitdir_violation`: `_snap`; append one byte to the LFS object; `_compare` exits 1 with a `gitdir` violation for that path whose `before` and `after` both start with `stat:` and differ (depends on: previous task) - Acceptance: `pytest -k lfs_object_size_change_is_gitdir_violation` passes.
- [ ] Add the `CHANGELOG.md` entry under `[Unreleased]` `### Changed` as written in Requirements - Acceptance: `rg -F "git-annex object stores in the git dir by size and modification time" CHANGELOG.md` hits.

## Success Criteria

- `pytest -k "lfs_and_annex_files_fingerprinted_by_size_and_mtime or lfs_object_size_change_is_gitdir_violation"` passes; the full suite passes under `dev/bin/release-checks`.
