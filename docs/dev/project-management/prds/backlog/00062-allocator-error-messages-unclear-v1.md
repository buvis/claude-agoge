---
design: skip
default_model: sonnet
model_tier_rationale: four message fixes in two functions, each pinned by a CLI test with exact expected text
---
# The PRD allocator prints misleading or incomplete errors

Source: agoge run 2026-11-29, findings 8, 11, 12 and 13 of 16 (LOW, verified, lanes trudy and walter), `docs/dev/project-management/audit-results/agoge-2026-11-29.md`. Decision: accepted 2026-12-11, options 1, approved as one cluster (the human approved the cluster). Finding 11 is restated against the code of PRD 00058, which this PRD must follow.

## Problem

The allocator's contract is one stderr line and exit 2. Four cases break it or mislead:

- Finding 8: `_repo_worktree_error` runs `git` without catching `OSError`. With file descriptors exhausted, or `git` missing from PATH, Python prints a 22-29 line traceback and exits 1.
- Finding 11: when `backlog` is a regular file or a dangling symlink, the user sees `[Errno 17] File exists`, which suggests a duplicate. After PRD 00058 the same cases would print `resolves outside`, which is also false.
- Finding 12: a `backlog` symlink that points inside the repo is refused (intended) with the message `resolves outside`, which is false.
- Finding 13: when `backlog` is read-only, the error shows only the bare name `00001-s-v1.md`, so the user cannot tell which directory to fix.

## Solution

In `allocate_prd_number.py`:

1. `main()`: wrap the call to `_repo_worktree_error(repo)` in `try/except OSError as exc`; print `allocate_prd_number: {exc}` to stderr and return 2.
2. In the directory-fd walk that PRD 00058 added (`_open_backlog_dir_fd`), change the `except OSError` branch that refuses on `ENOTDIR` or `ELOOP`. `ELOOP` raises `SystemExit(f"{path} is a symlink; refusing")` and `ENOTDIR` raises `SystemExit(f"{path} is not a directory")`, where `path` is the full path of the component that failed to open. The `resolves outside` message stays only for the realpath and identity checks.
3. Wrap every other `OSError` from `os.mkdir` or `os.open` in that walk, and the non-`EEXIST` `OSError` in `_claim_number`, as `OSError(exc.errno, exc.strerror, str(path))` raised `from exc`, where `path` is the full path of the component or of `backlog / name`. The one-line printer then shows `[Errno 13] Permission denied: '<full path>'`.

## Requirements

### Must have
- With `PATH` set to an empty directory, the CLI exits 2 with exactly one stderr line starting `allocate_prd_number: `.
- A regular-file `backlog` prints a line containing `is not a directory`; a dangling-symlink `backlog` and an in-repo symlink `backlog` print a line containing `is a symlink; refusing` and not `resolves outside`. All exit 2 with one line.
- A read-only `backlog` prints a line that contains the full `backlog` path.
- `test_cli_refuses_backlog_symlink_leaving_repo`, `test_cli_read_only_backlog_exits_2_with_one_line` and every other allocator test pass.
- `CHANGELOG.md` `[Unreleased]` `### Fixed`: `- **run-agoge**: PRD number allocator reports a missing git, a non-directory or symlinked backlog, and a permission error in one accurate line`.

### Nice to have
- None.

## Implementation

### Module: allocator
- **Location**: `skills/run-agoge/scripts/allocate_prd_number.py`, `skills/run-agoge/scripts/test_allocate_prd_number.py`, `CHANGELOG.md`
- **Responsibility**: every refusal is one line that names the real cause and the full path.
- **Exports**: none
- New symbols: `test_cli_missing_git_exits_2_with_one_line`, `test_cli_non_directory_backlog_says_not_a_directory`, `test_cli_symlinked_backlog_says_symlink`, `test_cli_read_only_backlog_error_names_full_path`
- **Risk**: step 2 and 3 edit code that PRD 00058 rewrites, so this PRD runs after it. `test_cli_refuses_backlog_symlink_leaving_repo` asserts only a non-zero exit code, so it survives the new text.

### Dependencies
- allocator: after PRD 00058 (allocator mkdir outside repo). Hard dependency: without it a regular-file `backlog` fails in `Path.mkdir` and never reaches the changed branch.

## Test Strategy

Every test runs the CLI through `subprocess.run([sys.executable, str(SCRIPT), ...])` like the neighbouring tests, on a `git init` repo under `tmp_path`, and asserts `returncode == 2` and `len(result.stderr.splitlines()) == 1`. Evidence from the run:

```
fd limit 4-8: alloc rc=1 stderr_lines=22 (29 at 7 and 8), ending OSError: [Errno 24] Too many open files
PATH=/nonexistent: same traceback, ending FileNotFoundError: ... 'git', exit 1
backlog-file rc=2 lines=1 :: allocate_prd_number: [Errno 17] File exists: '.../prds/backlog'
sym-backlog-in rc=2 lines=1 :: allocate_prd_number: .../r2b/docs/dev/project-management/prds/backlog resolves outside .../r2b
backlog-555 rc=2 lines=1 :: allocate_prd_number: [Errno 13] Permission denied: '00001-s-v1.md'
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_cli_missing_git_exits_2_with_one_line` in `skills/run-agoge/scripts/test_allocate_prd_number.py`: `git init` a repo under `tmp_path`; an empty directory `nogit` under `tmp_path`; run the CLI with `env={"PATH": str(nogit)}`; assert exit 2, one stderr line, and the line starts with `allocate_prd_number: ` - Acceptance: `pytest -k cli_missing_git_exits_2_with_one_line` fails on the unmodified script.
- [ ] In `main()`, catch `OSError` around `_repo_worktree_error(repo)` as written in the Solution, step 1 (depends on: previous task) - Acceptance: `pytest -k cli_missing_git_exits_2_with_one_line` passes.
- [ ] Add the three message tests in the same file, each with a `git init` repo under `tmp_path` and `docs/dev/project-management/prds` created: `test_cli_non_directory_backlog_says_not_a_directory` (`backlog` is a regular file; stderr contains `is not a directory`); `test_cli_symlinked_backlog_says_symlink` (parametrized over two cases: `backlog` is a symlink to an existing directory inside the repo, and `backlog` is a dangling symlink; stderr contains `is a symlink; refusing` and does not contain `resolves outside`); `test_cli_read_only_backlog_error_names_full_path` (`backlog` created with mode `0o555`, restored to `0o700` in a `finally`; stderr contains `str(backlog)`) (depends on: PRD 00058 landed) - Acceptance: `pytest -k "non_directory_backlog_says_not_a_directory or symlinked_backlog_says_symlink or read_only_backlog_error_names_full_path"` fails on the script as it stands after PRD 00058.
- [ ] Apply the Solution steps 2 and 3 to the walk and to `_claim_number` (depends on: previous task) - Acceptance: `pytest -k "non_directory_backlog_says_not_a_directory or symlinked_backlog_says_symlink or read_only_backlog_error_names_full_path"` passes and `pytest skills/run-agoge/scripts/test_allocate_prd_number.py` passes.
- [ ] Add the `CHANGELOG.md` entry under `[Unreleased]` `### Fixed` as written in Requirements - Acceptance: `rg -F "reports a missing git, a non-directory or symlinked backlog" CHANGELOG.md` hits.

## Success Criteria

- The four new tests pass; the full suite passes under `dev/bin/release-checks`.
