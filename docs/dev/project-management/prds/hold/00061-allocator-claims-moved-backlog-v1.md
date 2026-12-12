---
design: skip
default_model: sonnet
model_tier_rationale: one post-create identity check with exact text, pinned by a test that moves the directory in a patched scan
---
# The PRD allocator claims a file in a backlog that was moved out of the repo

Source: agoge run 2026-11-29, finding 7 of 16 (LOW, verified, lane trudy), `docs/dev/project-management/audit-results/agoge-2026-11-29.md`. Decision: accepted 2026-12-11, option 1 (re-check after create), as its own PRD.

## Problem

`allocate_prd_number.py` keeps a checked fd on `backlog` and creates the claim file through it. If `backlog` is renamed out of the repo while `claimed_numbers` scans, the fd follows the moved directory: the file is created there, and the CLI prints the in-repo path with exit 0. In the run, 29 of 30 attempts printed a path where no file existed, and each claimed 20001 again because each new `backlog` was empty. The caller is told a PRD exists where nothing exists, and duplicate numbers become possible.

## Solution

In `_claim_number`, after the exclusive create succeeds and before the return, compare `os.fstat(dir_fd)` with `os.stat(backlog)`. If `os.stat` raises `FileNotFoundError`, or the `(st_dev, st_ino)` pairs differ, remove the new file with `os.unlink(name, dir_fd=dir_fd)` and raise `SystemExit(f"{backlog} moved during the claim")`. `main()` already turns `SystemExit` into one stderr line and exit 2. Add one sentence to the module docstring: a directory moved after this check is out of scope.

## Requirements

### Must have
- When `backlog` is replaced during the claim, `claim()` raises `SystemExit` containing `moved during the claim`, and no claim file exists at the in-repo path or in the moved directory.
- A claim with no race still returns the path, and every other allocator test passes.
- `CHANGELOG.md` `[Unreleased]` `### Fixed`: `- **run-agoge**: PRD number allocator no longer prints a claimed path when the backlog directory was moved during the claim`.

### Nice to have
- None.

## Implementation

### Module: allocator
- **Location**: `skills/run-agoge/scripts/allocate_prd_number.py`, `skills/run-agoge/scripts/test_allocate_prd_number.py`, `CHANGELOG.md`
- **Responsibility**: never report a claim whose file is not in the backlog the caller sees.
- **Exports**: none
- New symbols: `test_claim_refuses_backlog_moved_during_scan`
- **Risk**: a small window remains between the re-check and the return; the attacker in this case already controls where the directory goes. PRD 00058 rewrites `_open_backlog_dir_fd`, not `_claim_number`; both can land in either order.

### Dependencies
- allocator: No dependencies (foundation)

## Test Strategy

The test moves the directory inside a patched `claimed_numbers`, so it needs no real race. Evidence from the run:

```
runs 30 codes {0: 29, 2: 1} and printed path missing, file found outside: 29,
for example ('<repo>/.../backlog/20001-race-v1.md', ['bk10'])
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_claim_refuses_backlog_moved_during_scan` in `skills/run-agoge/scripts/test_allocate_prd_number.py`: create `docs/dev/project-management/prds/backlog` under `tmp_path`; an empty `outside` directory from `tmp_path_factory`; `monkeypatch.setattr` `allocate_prd_number.claimed_numbers` to a function that returns `set()` after it renames `backlog` to `outside / "moved"` and recreates an empty `backlog`; `claim(tmp_path, "racing-slug")` raises `SystemExit` whose text contains `moved during the claim`; the new `backlog` and `outside / "moved"` hold no file - Acceptance: `pytest -k claim_refuses_backlog_moved_during_scan` fails on the unmodified script.
- [ ] In `_claim_number`, add the post-create identity check and the docstring sentence as written in the Solution (depends on: previous task) - Acceptance: `pytest -k claim_refuses_backlog_moved_during_scan` passes and `pytest skills/run-agoge/scripts/test_allocate_prd_number.py` passes.
- [ ] Add the `CHANGELOG.md` entry under `[Unreleased]` `### Fixed` as written in Requirements - Acceptance: `rg -F "moved during the claim" CHANGELOG.md` hits.

## Success Criteria

- `pytest -k claim_refuses_backlog_moved_during_scan` passes; the full suite passes under `dev/bin/release-checks`.
