---
design: skip
default_model: opus
model_tier_rationale: fd-relative directory creation with a per-component identity check, under a race, across two functions and three existing tests
---
# The PRD allocator creates a backlog directory outside the repo when prds is swapped during the run

Source: agoge run 2026-11-25, finding 18 of 18 (LOW, verified, lanes trudy and wendy), `docs/dev/project-management/audit-results/agoge-2026-11-25.md`. Decision: accepted, option 1 (create components through directory fds). Also decides finding 6 of `agoge-2026-11-29.md` (repeat).

## Problem

`claim()` in `allocate_prd_number.py` calls `backlog.mkdir(parents=True, exist_ok=True)` before `_open_backlog_dir_fd` runs its `O_NOFOLLOW` open and realpath check. If `prds` is swapped for a symlink to an outside directory after `main()`'s check, `mkdir` follows it and creates `backlog/` outside the repo. The claim is then refused and no PRD file is written there, but an empty stray directory is left behind. The CHANGELOG entry "no longer writes outside the repo" is true for files only.

## Solution

`_open_backlog_dir_fd(backlog, repo)` keeps its signature and its `SystemExit(f"{backlog} resolves outside {repo}")` refusal, but builds the path one component at a time, and `claim()` drops its `backlog.mkdir(...)` call:

1. `fd = os.open(os.path.realpath(repo), os.O_RDONLY | os.O_DIRECTORY)`.
2. For each name in `docs`, `dev`, `project-management`, `prds`, `backlog`: `os.mkdir(name, 0o777, dir_fd=fd)`, ignoring `FileExistsError`; then `child = os.open(name, flags, dir_fd=fd)` with `flags = os.O_RDONLY | os.O_DIRECTORY`, plus `os.O_NOFOLLOW` for `backlog` only. `ELOOP` or `ENOTDIR` from that open refuses. Then verify `child` the way the function verifies the backlog today: `os.path.realpath(<repo>/<components so far>)` lies under `os.path.realpath(repo)`, and `os.fstat(child)` has the same `(st_dev, st_ino)` as `os.stat` of that real path; otherwise refuse. Close `fd` and continue with `child`.
3. Return the last fd (the backlog's). Every fd is closed on every error path.

So a directory is only ever created inside a parent whose fd was proven inside the repo. A `prds` symlink that stays inside the repo still works (`test_cli_follows_symlink_inside_repo`); a `backlog` symlink is still refused, as today.

## Requirements

### Must have
- With `prds` already a symlink to an outside directory when `claim()` runs, `claim()` refuses with "resolves outside" and the outside directory stays empty (no `backlog/` in it).
- `test_cli_follows_symlink_inside_repo`, `test_cli_read_only_backlog_exits_2_with_one_line` and every other allocator test pass.
- `CHANGELOG.md` `[Unreleased]` `### Fixed`: `- **run-agoge**: PRD number allocator no longer creates a backlog directory outside the repo when prds is swapped for a symlink during the run`.

### Nice to have
- None.

## Implementation

### Module: allocator
- **Location**: `skills/run-agoge/scripts/allocate_prd_number.py`, `skills/run-agoge/scripts/test_allocate_prd_number.py`, `CHANGELOG.md`
- **Responsibility**: create and open the backlog directory without ever creating anything outside the repo.
- **Exports**: none (`_open_backlog_dir_fd` keeps its signature).
- New symbols: `test_claim_creates_no_directory_outside_when_prds_points_outside`
- **Risk**: more fd handling; the flock claim path must still get the backlog fd. `test_claim_refuses_prds_ancestor_swapped_before_open` triggers its swap on `os.open` of the full backlog path, which the new code never makes, so its trigger changes as the second task states; its assertions stay. A directory moved out of the repo after its fd was verified is not covered (finding 7 of `agoge-2026-11-29.md`).

### Dependencies
- allocator: No dependencies (foundation)

## Test Strategy

The new test sets up the state after the swap directly, as wendy's staged probe did, so it needs no race. Evidence from the run:

```
Trudy's swapper ran 300 times: `ok=23 refused=43 backlog-dir-created-outside=72
files-created-outside=0`. Wendy staged the same post-swap state by calling `claim()` directly
(mocked race), and `outside2/backlog` was created.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_claim_creates_no_directory_outside_when_prds_points_outside` in `skills/run-agoge/scripts/test_allocate_prd_number.py`: an empty outside directory from `tmp_path_factory`; create `docs/dev/project-management` under `tmp_path`; make `docs/dev/project-management/prds` a symlink to the outside directory; `claim(tmp_path, "escaping-slug")` raises `SystemExit` whose text contains `resolves outside`, and `list(outside.rglob("*"))` is empty - Acceptance: `pytest -k claim_creates_no_directory_outside_when_prds_points_outside` fails on the unmodified script.
- [ ] Rewrite `_open_backlog_dir_fd` to walk and create the five components through directory fds with the per-component check, as written in the Solution, and remove `backlog.mkdir(...)` from `claim()`; in `test_claim_refuses_prds_ancestor_swapped_before_open`, make the swap fire on the first `os.open` whose path is the full backlog path or the bare name `"backlog"`, keeping its assertions (depends on: previous task) - Acceptance: `pytest -k claim_creates_no_directory_outside_when_prds_points_outside` passes and `pytest skills/run-agoge/scripts/test_allocate_prd_number.py` passes.
- [ ] Add the `CHANGELOG.md` entry under `[Unreleased]` `### Fixed` as written in Requirements - Acceptance: `rg -F "no longer creates a backlog directory outside the repo" CHANGELOG.md` hits.

## Success Criteria

- `pytest -k claim_creates_no_directory_outside_when_prds_points_outside` passes; the full suite passes under `dev/bin/release-checks`.
