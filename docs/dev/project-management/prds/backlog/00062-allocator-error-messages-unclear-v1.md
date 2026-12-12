---
design: skip
default_model: sonnet
model_tier_rationale: four message fixes in four functions, each pinned by a CLI test with exact expected text
---
# The PRD allocator prints misleading or incomplete errors

Source: agoge run 2026-11-29, findings 8, 11, 12 and 13 of 16 (LOW, verified, lanes trudy and walter), `docs/dev/project-management/audit-results/agoge-2026-11-29.md`. Decision: accepted 2026-12-11, options 1, approved as one cluster (the human approved the cluster). Findings 11 and 12 were first written against the code of PRD 00058. That PRD went on hold on 2026-12-11, so the backlog review of 2026-12-13 restated both against the current code; the messages and the cases are unchanged (`docs/dev/project-management/audit-results/backlog-review-2026-12-13.md`).

## Problem

The allocator's contract is one stderr line and exit 2. Four cases break it or mislead:

- Finding 8: `_repo_worktree_error` runs `git` without catching `OSError`. With file descriptors exhausted, or `git` missing from PATH, Python prints a 22-29 line traceback and exits 1.
- Finding 11: when `backlog` is a regular file or a dangling symlink, `backlog.mkdir(parents=True, exist_ok=True)` in `claim()` raises `FileExistsError`, and the user sees `[Errno 17] File exists`, which suggests a duplicate.
- Finding 12: a `backlog` symlink that points inside the repo is refused (intended) with the message `resolves outside`, which is false.
- Finding 13: when `backlog` is read-only, the error shows only the bare name `00001-s-v1.md`, so the user cannot tell which directory to fix.

## Solution

In `allocate_prd_number.py`:

1. `main()`: wrap the call to `_repo_worktree_error(repo)` in `try/except OSError as exc`; print `allocate_prd_number: {exc}` to stderr and return 2.
2. One refusal rule for a `backlog` that is not a usable directory: `SystemExit(f"{backlog} is a symlink; refusing")` when `os.path.islink(backlog)` is true, else `SystemExit(f"{backlog} is not a directory")`. Two places use it:
   - `claim()`: a `FileExistsError` from `backlog.mkdir(parents=True, exist_ok=True)` (a regular file or a dangling symlink).
   - `_open_backlog_dir_fd`: the `except OSError` branch of the `os.open` that handles `ELOOP` and `ENOTDIR`, in place of `resolves outside`. The errno does not pick the message, because the errno for a symlink opened with `O_DIRECTORY | O_NOFOLLOW` can differ by platform.
   The `resolves outside` message stays only for the realpath and identity checks.
3. `_claim_number`: re-raise the non-`EEXIST` `OSError` of the exclusive create as `OSError(exc.errno, exc.strerror, str(backlog / name))`, raised `from exc`. The one-line printer then shows `[Errno 13] Permission denied: '<full path>'`.

## Requirements

### Must have
- With `PATH` set to an empty directory, the CLI exits 2 with exactly one stderr line starting `allocate_prd_number: `.
- A regular-file `backlog` prints a line containing `is not a directory`; a dangling-symlink `backlog` and an in-repo symlink `backlog` print a line containing `is a symlink; refusing` and not `resolves outside`. All exit 2 with one line.
- A read-only `backlog` prints a line that contains the full `backlog` path.
- `test_claim_rejects_backlog_symlink_at_claim_time` asserts the new text `is a symlink; refusing`. `test_claim_refuses_prds_ancestor_swapped_before_open`, `test_cli_refuses_backlog_symlink_leaving_repo`, `test_cli_read_only_backlog_exits_2_with_one_line` and every other allocator test pass unchanged.
- `CHANGELOG.md` `[Unreleased]` `### Fixed`: `- **run-agoge**: PRD number allocator reports a missing git, a non-directory or symlinked backlog, and a permission error in one accurate line`.

### Nice to have
- None.

## Implementation

### Module: allocator
- **Location**: `skills/run-agoge/scripts/allocate_prd_number.py`, `skills/run-agoge/scripts/test_allocate_prd_number.py`, `CHANGELOG.md`
- **Responsibility**: every refusal is one line that names the real cause and the full path.
- **Exports**: none
- New symbols: `test_cli_missing_git_exits_2_with_one_line`, `test_cli_non_directory_backlog_says_not_a_directory`, `test_cli_symlinked_backlog_says_symlink`, `test_cli_read_only_backlog_error_names_full_path`
- **Risk**: `test_claim_rejects_backlog_symlink_at_claim_time` asserts `resolves outside` for a symlinked `backlog` and changes with this PRD, as the third task states. `test_cli_refuses_backlog_symlink_leaving_repo` is refused by `main()`'s own check and keeps its text. If the held PRD 00058 returns to the backlog, its rewrite of `claim()` must keep these messages.

### Dependencies
- allocator: No dependencies (foundation)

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
- [ ] Add `test_cli_missing_git_exits_2_with_one_line` in `skills/run-agoge/scripts/test_allocate_prd_number.py`: `git init` a repo under `tmp_path`; an empty directory `nogit` under `tmp_path`; run the CLI through `subprocess.run([sys.executable, str(SCRIPT), ...])` with `env={"PATH": str(nogit)}`; assert exit 2, one stderr line, and the line starts with `allocate_prd_number: ` - Acceptance: `pytest -k cli_missing_git_exits_2_with_one_line` fails on the unmodified script.
- [ ] In `main()`, wrap the call to `_repo_worktree_error(repo)` in `try/except OSError as exc`, print `allocate_prd_number: {exc}` to stderr and return 2 (depends on: previous task) - Acceptance: `pytest -k cli_missing_git_exits_2_with_one_line` passes.
- [ ] Add three message tests in the same file. Each runs the CLI through `subprocess.run([sys.executable, str(SCRIPT), ...])` on a `git init` repo under `tmp_path` with `docs/dev/project-management/prds` created, and asserts exit 2 and one stderr line: `test_cli_non_directory_backlog_says_not_a_directory` (`backlog` is a regular file; stderr contains `is not a directory`); `test_cli_symlinked_backlog_says_symlink` (parametrized over two cases: `backlog` is a symlink to an existing directory inside the repo, and `backlog` is a dangling symlink; stderr contains `is a symlink; refusing` and does not contain `resolves outside`); `test_cli_read_only_backlog_error_names_full_path` (`backlog` created with mode `0o555`, restored to `0o700` in a `finally`; stderr contains `str(backlog.resolve())`). In `test_claim_rejects_backlog_symlink_at_claim_time`, change the asserted text from `resolves outside` to `is a symlink; refusing`. Premise: `rg -n "resolves outside" skills/run-agoge/scripts/test_allocate_prd_number.py` hits exactly two lines, one in `test_claim_rejects_backlog_symlink_at_claim_time` and one in `test_claim_refuses_prds_ancestor_swapped_before_open`; if it hits elsewhere, skip that edit and report (depends on: previous task) - Acceptance: `pytest -k "non_directory_backlog_says_not_a_directory or symlinked_backlog_says_symlink or read_only_backlog_error_names_full_path"` fails on the unmodified script.
- [ ] Use one refusal rule for a `backlog` that is not a usable directory: `SystemExit(f"{backlog} is a symlink; refusing")` when `os.path.islink(backlog)` is true, else `SystemExit(f"{backlog} is not a directory")`. Apply it in `claim()` to a `FileExistsError` from `backlog.mkdir(parents=True, exist_ok=True)`, and in `_open_backlog_dir_fd` to the `except OSError` branch that handles `ELOOP` and `ENOTDIR`, in place of `resolves outside`; keep `resolves outside` for the realpath and identity checks. In `_claim_number`, re-raise the non-`EEXIST` `OSError` as `OSError(exc.errno, exc.strerror, str(backlog / name))` raised `from exc` (depends on: previous task) - Acceptance: `pytest -k "non_directory_backlog_says_not_a_directory or symlinked_backlog_says_symlink or read_only_backlog_error_names_full_path"` passes and `pytest skills/run-agoge/scripts/test_allocate_prd_number.py` passes.
- [ ] Add to `CHANGELOG.md` under `[Unreleased]` `### Fixed` the entry `- **run-agoge**: PRD number allocator reports a missing git, a non-directory or symlinked backlog, and a permission error in one accurate line` - Acceptance: `rg -F "reports a missing git, a non-directory or symlinked backlog" CHANGELOG.md` hits.

## Success Criteria

- The four new tests pass; the full suite passes under `dev/bin/release-checks`.
