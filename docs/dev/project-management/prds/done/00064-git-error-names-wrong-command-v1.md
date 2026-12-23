---
design: skip
default_model: sonnet
model_tier_rationale: one small pure helper with exact behavior, pinned by a unit test and one real-git test
---
# A git error in the dirty-file check is reported as "git -c failed"

Source: agoge run 2026-11-29, finding 10 of 16 (LOW, verified, lane trudy), `docs/dev/project-management/audit-results/agoge-2026-11-29.md`. Decision: accepted 2026-12-11, option 1 (name the subcommand in every `_run_git` message).

## Problem

`_run_git` in `target_snapshot.py` builds its error from `args[0]`. The dirty-file check starts its arguments with `-c core.bigFileThreshold=1m`, so a failure there reads `git -c failed: ...` and does not name the command. Evidence: `snapshot` on a repo whose gitlink `sub1` is a symlink printed `target_snapshot: git -c failed: error: expected submodule path 'sub1' not to be a symbolic link` and exited 2. The error still fails closed; the operator cannot tell which step failed.

## Solution

Add `_git_subcommand(args: tuple[str, ...]) -> str` to `target_snapshot.py`. It walks `args`, skips `-c` together with the value that follows it, skips any other argument that starts with `-`, and returns the first remaining argument; if none remains it returns `args[0]`, or `"?"` when `args` is empty. `_run_git` uses it for every `git {name} ...` message it builds (the failure message today, and the timeout message that PRD 00052 adds when that PRD has landed).

## Requirements

### Must have
- `_git_subcommand(("-c", "core.bigFileThreshold=1m", "status", "--porcelain=v1"))` returns `status`; `_git_subcommand(("ls-files", "-z"))` returns `ls-files`.
- A git failure in the dirty-file check prints `git status failed:` and never `git -c failed:`.
- Every existing test passes.
- `CHANGELOG.md` `[Unreleased]` `### Fixed`: `- **run-agoge**: target snapshot errors name the failing git command instead of "git -c"`.

### Nice to have
- None.

## Implementation

### Module: git runner
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_repo_state.py`, `CHANGELOG.md`
- **Responsibility**: name the real git command in every error.
- **Exports**: none
- New symbols: `_git_subcommand`, `test_git_subcommand_skips_config_options`, `test_symlinked_gitlink_error_names_status`
- **Risk**: parsing argv in an error path; the helper has a fallback so it cannot raise.

### Dependencies
- git runner: no hard dependency. If PRD 00052 (adds a timeout message beside the failure message) has landed, both messages use the helper.

## Test Strategy

Evidence from the run:

```
snapshot on a repo whose gitlink sub1 is a symlink:
target_snapshot: git -c failed: error: expected submodule path 'sub1' not to be a symbolic link
(exit 2)
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_git_subcommand_skips_config_options` in `skills/run-agoge/scripts/test_target_snapshot_repo_state.py`, calling `target_snapshot._git_subcommand` on `("-c", "core.bigFileThreshold=1m", "status", "--porcelain=v1")` (expects `status`), on `("ls-files", "-z")` (expects `ls-files`), on `("-c", "a=b", "-c", "c=d", "diff")` (expects `diff`), on `("-z",)` (expects `-z`) and on `()` (expects `?`) - Acceptance: `pytest -k git_subcommand_skips_config_options` fails on the unmodified script.
- [ ] Add `_git_subcommand(args: tuple[str, ...]) -> str` to `target_snapshot.py`: it walks `args`, skips `-c` together with the value that follows it, skips any other argument that starts with `-`, and returns the first remaining argument; if none remains it returns `args[0]`, or `"?"` when `args` is empty. `_run_git` uses it for the name in every `git {name} ...` message it builds: the `failed` message, and the `timed out` message if `_run_git` has one (depends on: previous task) - Acceptance: `pytest -k git_subcommand_skips_config_options` passes.
- [ ] Add `test_symlinked_gitlink_error_names_status` in the same file: copy `template_target`; create `outside/sub1` under `tmp_path` as a committed `git init` repo; `_git` `update-index --add --cacheinfo 160000,<its HEAD sha>,sub1` in the target and commit; `os.symlink(outside / "sub1", target / "sub1")`; `_run(tmp_path, env, "snapshot", str(target), str(tmp_path / "s.json"))`; `_assert_exit2(result)`; stderr contains `git status failed` and does not contain `git -c failed` (depends on: previous task) - Acceptance: `pytest -k symlinked_gitlink_error_names_status` passes and `pytest skills/run-agoge/scripts/test_target_snapshot_repo_state.py` passes.
- [ ] Add to `CHANGELOG.md` under `[Unreleased]` `### Fixed` the entry `- **run-agoge**: target snapshot errors name the failing git command instead of "git -c"` - Acceptance: `rg -F "name the failing git command instead of" CHANGELOG.md` hits.

## Success Criteria

- Both new tests pass; the full suite passes under `dev/bin/release-checks`.
