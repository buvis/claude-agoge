---
prd: docs/dev/project-management/prds/wip/00044-split-long-snapshot-and-allocator-functions-v1.md
review: 2
date: 2026-11-29
head_sha: 9b2ceabe1952495aa7f3d456678d5966d52f8d2b
codex_thread_id: 01a224aa-dfb1-7401-a31e-a0ec28a8506d
reviewers: alice,blake,bob,carl
agents:
  alice: available
  blake: available
  bob: available
  carl: available
dispatch_rows:
  bob: ba1f2294
  carl: 905efe1b
---

# Review: 00044-split-long-snapshot-and-allocator-functions-v1

Diff range: `4c10289e52ab09362372e5dda0854f8c73012609..9b2ceabe1952495aa7f3d456678d5966d52f8d2b`

codex_rung_guard: not fired

pack: ok

Consensus engine: legacy (single Alice subagent). Doubt reviewer: codex (Bob). Eve not active.

## Review Summary

Incremental review of the cycle 1 rework (tasks 3 and 4). All 4 tasks completed.
Both cycle 1 blockers are resolved: R1 (git-call order in `take_snapshot`) was
confirmed restored by Alice line-by-line against `dd10e9095ac2`, and by Blake
independently; R2 (`_open_backlog_dir_fd` fd leak) is closed on every error path.
No CRITICAL and no HIGH finding survives this cycle.

### Agent Status

- alice: ran (Claude subagent, consensus lens, legacy engine)
- blake: ran (Claude subagent, blind lens, PRD-only)
- bob: ran (codex, doubt lens D1-D5 + de-slop, resumed thread 01a224aa)
- carl: ran (gemini via copilot backend, no issues found)

Bob's prompt was the inlined shape (head block, context, diff, persona with the
two edits), 83453 bytes; his dispatch row's `prompt_bytes` measured the staged
render and understates it.

No verification-check queue was written this cycle: Eve did not run, Bob's
VERIFY bucket was empty, and `source: "bob"` is reserved.

No prior-cycle check queue existed, so nothing was carried forward. The
mechanical test-check blocks produced no `[MECH]` lines (the diff touches no
test function).

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/4] | 🟡 | The R1 rework moved `_gitdir_files(repo)` out of the dict literal, so it now runs before `untracked_fingerprints`. In the original, the fingerprint comprehension ran first, then gitdir. No git call moves, because `_fingerprint` only stats and reads files. But when both steps would raise `Fail` (an unreadable untracked file and a failing gitdir walk or rev-parse), a different reason now surfaces first. Fix: compute `untracked_fingerprints = {path: _fingerprint(repo, path) for path in untracked}` as a local before `gitdir = _gitdir_files(repo)`, then use it in the dict. This restores the original order exactly and keeps `take_snapshot` under 50 lines (now 39). | skills/run-agoge/scripts/target_snapshot.py:497 | 3 | ALICE, BOB |
| R2 | [1/4] | ⚪ | The pass and skip counts cannot be compared to the baseline from the gate block (counts unavailable). My narrow run of the six allocator and snapshot test files gave 166 passed, 2 skipped. A full-suite count was not verified. | N/A | general | BLAKE |
| R3 | [1/4] | ⚪ | `_open_backlog_dir_fd` now closes the fd with `except BaseException`, replacing the original single `try/finally`. This is behavior-equivalent, and it fixes an fd leak on error paths. It is a small structural change beyond a pure extraction, but it stays within the spirit of the refactor. | skills/run-agoge/scripts/allocate_prd_number.py:73 | 2 | BLAKE |

Rubric verdicts that read `fail`: Alice R9 and Bob R9 both trace to R1 above.
Bob R1 (`Tests cover every new behavior`) fails because the PRD forbids test-file
changes, so no new test ships by design; it raised no issue line.

## Alice

Incremental review, cycle 2, of 00044 (rework since 4c10289e52ab). Suite run by Alice: 300 passed, 2 skipped, matching the baseline.

Prior findings:

- R1 (git-call order in `take_snapshot`): resolved for git calls. `skills/run-agoge/scripts/target_snapshot.py:489-497` now runs symbolic-ref, rev-parse, for-each-ref, worktree list, submodules, untracked, ignored, config, index, dirty, gitdir. Compared line by line with `dd10e9095ac2:target_snapshot.py`: the git-call order is identical. The dict literal at line 498 makes no git call. `cache_clear()` is still the first statement.
- R2 (fd leak in `_open_backlog_dir_fd`): resolved. `skills/run-agoge/scripts/allocate_prd_number.py:65-76` wraps the realpath, commonpath, fstat and stat checks in `try/except BaseException: os.close(dir_fd); raise`. On success the fd is returned open and `claim` closes it in its `finally`. The SystemExit messages are unchanged.
- R3-R8 are settled and were not re-raised.

New findings:

[ALICE] ⚪ The R1 rework moved `_gitdir_files(repo)` out of the dict literal, so it now runs before `untracked_fingerprints`. In the original, the fingerprint comprehension ran first, then gitdir. No git call moves, because `_fingerprint` only stats and reads files. But when both steps would raise `Fail` (an unreadable untracked file and a failing gitdir walk or rev-parse), a different reason now surfaces first. Fix: compute `untracked_fingerprints = {path: _fingerprint(repo, path) for path in untracked}` as a local before `gitdir = _gitdir_files(repo)`, then use it in the dict. This restores the original order exactly and keeps `take_snapshot` under 50 lines (now 39). | File: skills/run-agoge/scripts/target_snapshot.py:497 | Task: 3

Other checks: no regression test was added for the fd-leak fix, but the PRD forbids test-file changes, so Alice did not raise it. Every function is still at most 50 lines. No debug statements or TODOs. The metrics, ledger and review-1.md files in the diff are autopilot bookkeeping, not code.

R1: pass
R2: pass
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: fail
R10: pass
R11: pass
R12: pass
R13: pass

## Blake

The refactor meets the spec. No behavior change found. Every function measured with `ast`: none is over 40 lines, so none is over the 50-line limit. Diffed `059f9e6^` against HEAD for both scripts and checked each split against the original.

- Git call order in `take_snapshot` is preserved. `_is_symlink_escaping.cache_clear()` (`skills/run-agoge/scripts/target_snapshot.py:482`) still runs first, then symbolic-ref, rev-parse, refs, worktrees, submodules, untracked, ignored, config, index, dirty, gitdir. The original dict-literal evaluation order was config, index, dirty, gitdir, and the new code matches it. Submodule recursion still goes through `take_snapshot`.
- Env construction stays in one place (`_run_git`, `_base_env`, `_config_env`). No helper builds its own env.
- `_filter_overrides` split: the cache check comes first; own discovery runs before the submodule `ls-files` and recursion, as before. Memoization and dedup unchanged (`target_snapshot.py:276`).
- `compare` split: violation order is structural, tracked, untracked, ignored, as before. `touched` is computed in a pure helper. Result shape unchanged (`target_snapshot.py:665`).
- Race fix in `claim`: the flock and the `O_CREAT|O_EXCL|O_NOFOLLOW` create sit together in `_claim_number` (`allocate_prd_number.py:79`). The fd is closed in `claim`'s `finally`. The exhaustion message still uses the final `number`.
- `main`: error strings and exit codes identical. `_repo_worktree_error` returns the same texts; `main` prints them and returns 2.
- `git diff --stat` shows no test file and no CHANGELOG change in the PRD's commits.
- Narrow run of the six allocator and snapshot test files: 166 passed, 2 skipped.

[BLAKE] ⚪ The pass and skip counts cannot be compared to the baseline from the gate block (counts unavailable). My narrow run of the six allocator and snapshot test files gave 166 passed, 2 skipped. A full-suite count was not verified. | File: N/A | Task: general
[BLAKE] ⚪ `_open_backlog_dir_fd` now closes the fd with `except BaseException`, replacing the original single `try/finally`. This is behavior-equivalent, and it fixes an fd leak on error paths. It is a small structural change beyond a pure extraction, but it stays within the spirit of the refactor. | File: skills/run-agoge/scripts/allocate_prd_number.py:73 | Task: 2

B1: pass
B2: pass
B3: pass
B4: pass
B5: pass
B6: pass
B7: pass
B8: pass
B9: pass
B10: pass
B11: pass
B12: pass
B13: pass
B14: pass
B15: pass
B16: pass
B17: pass
B18: pass
B19: pass

## Bob

FIX:
[BOB] 🟡 `take_snapshot` now reads Git metadata before fingerprinting untracked files. The original read metadata afterward, so a metadata change during fingerprinting can produce a different snapshot. Compute untracked fingerprints and sort ignored paths before calling `_gitdir_files(repo)`. | File: skills/run-agoge/scripts/target_snapshot.py:497 | Task: 3

VERIFY:
- (none)

KNOWN:
- (none)

R1: fail
R2: pass
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: fail
R10: pass
R11: pass
R12: pass
R13: pass

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Carl

Carl read the review context, the rework diff and the engram pack, ran the
scripts test suite and `ruff check` / `ruff format --check` under `uv`, and
re-measured every function's line count with `ast`. No function exceeds 50
lines.

[CARL] ✅ No issues found

R1: pass
R2: pass
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: pass
R10: pass
R11: pass
R12: pass
R13: pass

## Follow-up Tasks Created

None by this skill (PRD 00249). The decision gate classifies this cycle's
findings and owns every task creation.

Verdict: 3 findings
Tests: 300 passed, 2 skipped (suite run this cycle, exit 0; `dev/bin/release-checks` emits no machine-readable summary line, so `autopilot verify` exited 3 and the counts were read from its log `docs/dev/tmp/gate-9b2ceab.log`)
