---
prd: docs/dev/project-management/prds/wip/00044-split-long-snapshot-and-allocator-functions-v1.md
review: 1
date: 2026-11-29
head_sha: 4c10289e52ab09362372e5dda0854f8c73012609
codex_thread_id: 01a224aa-dfb1-7401-a31e-a0ec28a8506d
reviewers: alice,blake,bob,carl
agents:
  alice: available
  blake: available
  bob: available
  carl: available
dispatch_rows:
  bob: 64c6c5a6
  carl: f8c520e6
---

# Review: 00044-split-long-snapshot-and-allocator-functions-v1

Diff range: `dd10e9095ac262edd728cea260da8ba61e63c4f8..4c10289e52ab09362372e5dda0854f8c73012609`

codex_rung_guard: not fired

pack: ok

Consensus engine: legacy (single Alice subagent). Doubt reviewer: codex (Bob). Eve not active.

## Review Summary

Reviewed: 2 completed tasks
PRDs checked: 00044-split-long-snapshot-and-allocator-functions-v1

### Agent Status

- Alice: ✅ Available
- Blake: ✅ Available
- Bob: ✅ Available (codex, thread 01a224aa)
- Carl: ✅ Available (backend=copilot model=gemini-3.8-flash)
- Eve: ⏸️ Disabled: doubt reviewer resolved to codex, guard not fired

Mechanical facts confirm the PRD's measurable goal: every function in both
touched files is at most 40 lines (largest `_structural_violations` 40,
`_own_filter_overrides` 39), so all five named targets are under the 50-line
limit. Both files are under the 800-line limit. No test file is in the diff.
The tautological-test check inspected 0 test functions; the fail-first replay
was skipped because the diff touches no test function.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [3/4] | 🟠 | take_snapshot changes the order of its git calls, which the PRD's Risk section names as the thing to avoid. The original ran symbolic-ref, rev-parse, for-each-ref, worktree list, then the submodule recursion (ls-files --stage plus recursive take_snapshot), untracked, ignored, and finally the dict's config, index, dirty and gitdir. The new code runs symbolic-ref, rev-parse, worktree list, untracked, ignored, and then evaluates refs, config, submodules and index inside the dict literal. for-each-ref moves after the untracked and ignored scans. The submodule recursion moves after the parent's untracked and ignored scans and after config. Snapshot JSON for a quiet repo stays the same, but which Fail surfaces first on a broken repo can change, and a repo changing mid-snapshot is now sampled at different points. The fix is to compute refs and submodules as named locals in the original order, before untracked, and keep the dict literal free of side-effecting calls. | skills/run-agoge/scripts/target_snapshot.py:489 | 1 | ALICE, BLAKE, BOB |
| R2 | [3/4] | 🟡 | _open_backlog_dir_fd leaks dir_fd on any exception other than the two SystemExit paths it closes explicitly. The original wrapped the realpath, commonpath, fstat and stat checks in try/finally with os.close(dir_fd). os.stat(resolved_backlog) can raise FileNotFoundError or OSError if the directory is swapped or removed after the open. os.path.commonpath can raise ValueError. Either one now leaks the fd, because claim() only enters its try/finally after this helper returns. The fix is to wrap the checks in try/except BaseException with os.close(dir_fd) and a re-raise, or to use try/finally with a success flag. This is a small behavior change, and the PRD requires none. | skills/run-agoge/scripts/allocate_prd_number.py:65 | 2 | ALICE, BLAKE, BOB |
| R3 | [1/4] | 🟡 | `compare` checks untracked fields before structural fields, changing which error direct callers receive for an incomplete snapshot. For example, an empty `before` now raises `KeyError('untracked')` where it raised `KeyError('head')`. Evaluate structural, tracked, untracked, and ignored checks in that order, then compute `touched`. | skills/run-agoge/scripts/target_snapshot.py:659 | 1 | BOB |
| R4 | [1/4] | 🟡 | `main` and `_repo_worktree_error` each build the same worktree error. Put both worktree checks and their shared error in one helper, keeping the directory check before the Git call. | skills/run-agoge/scripts/allocate_prd_number.py:120 | 2 | BOB |
| R5 | [1/4] | ⚪ | compare calls _untracked_violations first, out of source order, to get `touched` (a second return value) while the violation list still has to be concatenated in the original order. This is correct, but the tuple return and the out-of-order call make the flow less obvious. Document in a comment that call order does not affect violation order, or compute `touched` in its own small helper. | skills/run-agoge/scripts/target_snapshot.py:544 | 1 | ALICE |
| R6 | [1/4] | ⚪ | The reviewed revision reports 300 passed and 2 skipped. Compare those counts with the recorded full-suite result for `dd10e9095ac2` to establish the required parity. | N/A | general | BOB |
| R7 | [1/4] | ⚪ | Check the byte-identity requirement by replaying the existing snapshot and allocator CLI fixtures at both revisions and comparing snapshot files, stdout, and stderr byte for byte, with exit codes compared separately. | N/A | general | BOB |
| R8 | [1/4] | ⚪ | Both dispatch metric logs already exceed 800 lines at the start of their append hunks. Changing telemetry retention falls outside the two-script refactor. | docs/dev/project-management/autopilot/dispatch-metrics.jsonl:932 | general | BOB |

Consolidation merged two citation pairs after suffix stripping: R1 merged
`target_snapshot.py:489` with `target_snapshot.py:496`, and R2 merged
`allocate_prd_number.py:65` with `allocate_prd_number.py:53`.

No verification-check queue was written this cycle: Eve did not run, and
`source: "bob"` is reserved, so the doubt lens produced no queueable VERIFY
entries. Bob's two VERIFY items reached the table as R6 and R7 and are
classified as ordinary findings.

## Alice

Suite: 300 passed, 2 skipped (74s). Mechanical facts show every function in
both files is at most 50 lines. Both files are under 800 lines (767 and 185).

Findings: R1 (git call order in `take_snapshot`), R2 (`_open_backlog_dir_fd`
fd leak), R5 (`compare` out-of-source-order call for `touched`).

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

No spec violations found; both issues rated Low. All 19 blind rubric rules pass.

What Blake checked: function length by `ast` (every function at most 40 lines);
public interfaces of `take_snapshot`, `compare`, `claim` and `main` unchanged,
with the same error strings and exit codes; no test file in the diff stat;
snapshot dict key order preserved, so the JSON stays byte-identical; `compare`
still builds violations in the order structural, tracked, untracked, ignored;
`_run_git`, `_base_env` and `_config_env` untouched, so env construction stays
in one place; `_filter_overrides` keeps its cache-first, own-discovery, then
submodule-recursion order; `_is_symlink_escaping.cache_clear()` is still the
first statement of `take_snapshot`; `_claim_number` holds both the `flock` and
the `O_CREAT|O_EXCL|O_NOFOLLOW` create in one helper, preserving the PRD 00035
race fix, with the 200-attempt give-up message unchanged; no changelog entry
and no new functionality, flags or dependencies.

He also ran the six snapshot and allocator test files directly: 166 passed,
2 skipped. He noted that the cycle's staged test-gate line carried no counts,
so he could not check the suite-wide baseline from it.

Findings: R1 (git call order, rated ⚪), R2 (`_open_backlog_dir_fd` fd leak,
rated ⚪).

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

Doubt lens (codex, static-only sandbox), prompt dispatched in the inlined shape.

FIX bucket: R1 (git call order in `take_snapshot`, rated 🟠), R2
(`_open_backlog_dir_fd` fd leak), R3 (`compare` evaluation order changes which
`KeyError` a direct caller sees on an incomplete snapshot), R4 (duplicate
worktree error construction in `main` and `_repo_worktree_error`).

VERIFY bucket: R6 (compare suite counts against the recorded baseline for
`dd10e9095ac2`), R7 (replay the snapshot and allocator CLI fixtures at both
revisions and compare bytes).

KNOWN bucket: R8 (both dispatch metric logs already exceed 800 lines; telemetry
retention is out of scope for this refactor).

R1: fail
R2: pass
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: fail
R10: fail
R11: pass
R12: pass
R13: fail

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Carl

[CARL] ✅ No issues found

Backend `copilot`, model `gemini-3.8-flash`. Carl read the context, the engram
pack and the full diff in three slices, ran the scripts' pytest suite and
`dev/bin/release-checks`, cross-read PRD 00010 for the repo-configured-programs
risk, checked both files' line counts, and inspected the git log.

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

None by this skill (PRD 00249): the decision gate in the review phase creates
every task this cycle needs.

Verdict: 8 findings
Tests: 300 passed, 2 skipped (suite run this cycle)
