---
prd: docs/dev/project-management/prds/wip/00043-split-oversized-snapshot-test-modules-v1.md
review: 2
date: 2026-11-29
head_sha: 049b2facc7714eab5043474ecb52b885115edadc
codex_thread_id: 01a2247f-9697-7321-9e50-abf519267f78
reviewers: alice,blake,bob,carl
agents:
  alice: available
  blake: available
  bob: available
  carl: available
dispatch_rows:
  bob: 28d07498
  carl: bf9bc4d5
---

# Review: 00043-split-oversized-snapshot-test-modules-v1

Diff range: `f91f77d81c6651e646c8447ecb9cee6f6ec3d765..049b2facc7714eab5043474ecb52b885115edadc`

codex_rung_guard: not fired

pack: ok

## Review Summary

Reviewed: 5 completed tasks
PRDs checked: 00043-split-oversized-snapshot-test-modules-v1
Incremental review (cycle 2), diff scoped to the cycle 1 rework commits.
Mechanical checks: 0 tautological-shape findings; fail-first replay reported 2 [MECH] lines (42 touched tests pass against the pre-change code), absorbed as R7 and R8 below.
Carl backend: copilot, model gemini-3.8-flash.
Bob resumed his cycle 1 codex thread.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [3/4] | 🟠 | Prior R1 is only partly resolved. The new note gives the "after" figures (139 passed, 2 skipped, 61s) and "293 collected" before the split. It records no "before" pass/skip counts and no "before" wall time. PRD Risk and Task 2 require wall time reported "before and after", and Task 2 requires the pass and skip counts to be shown matching. The note also does not say the collected count after the split equals 293. Review 1 measured 302 for the full suite at HEAD, and the note does not explain the 293 vs 302 gap. | docs/dev/project-management/reviews/00043-task1-acceptance-note.md:8 | 3 | ALICE, BLAKE, BOB |
| R2 | [2/4] | 🟡 | The acceptance record sits in docs/dev/project-management/reviews/ rather than the commit message that Task 1 named, and the collected-names list is not cited as saved under docs/dev/tmp/. The note explains why it did not rewrite 7d17314, which is reasonable. The reviewer should treat the PRD acceptance as met by substitution, not literally. | docs/dev/project-management/reviews/00043-task1-acceptance-note.md:3 | 3 | ALICE, BLAKE |
| R3 | [1/4] | 🟡 | The rename to `gitdir_limits` still leaves both ref restore tests under an unrelated filename. Move them to the compare module, which already covers ref restoration. | skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py:65 | 5 | BOB |
| R4 | [1/4] | 🟡 | Both dispatch logs record two successful completions with different elapsed times for each of the same two dispatch IDs. This can double-count successful dispatches and skew latency reports. | docs/dev/project-management/autopilot/dispatch-metrics.jsonl:925 | general | BOB |
| R5 | [1/4] | ⚪ | No before pass/skip counts were recorded. The after figures (300 passed, 2 skipped) match the 302 collected both times. The two skips are filesystem-dependent non-UTF-8 name tests, so they should match on this host. | docs/dev/tmp/gate-00043-c2.log:11 | 2 | BLAKE |
| R6 | [1/4] | ⚪ | The task text says "pass and skip counts must match". The evidence only shows that the total test count matches. | N/A | 2 | BLAKE |
| R7 | [1/4] | 🟡 | 16 touched test(s) pass against the pre-change code: test_utf8_restore_command_is_unchanged, test_fingerprint_matches_whole_file_sha256, test_large_dirty_file_snapshot_peak_rss_under_48_mib, test_fifo_in_git_dir_does_not_hang_snapshot, test_git_dir_symlink_recorded_by_target_not_content, test_changed_git_dir_special_file_is_reported +10 more | skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py | general | mech-check |
| R8 | [1/4] | 🟡 | 26 touched test(s) pass against the pre-change code: test_overwritten_untracked_file_is_untracked_modified_violation, test_deleted_ignored_file_is_ignored_removed_violation, test_deleted_ignored_dir_is_ignored_removed_violation, test_allow_exempts_untracked_modified_and_ignored_removed, test_deleted_child_of_ignored_dir_with_surviving_sibling_is_ignored_removed_violation, test_deleted_empty_ignored_dir_is_ignored_removed_violation +20 more | skills/run-agoge/scripts/test_target_snapshot_repo_state.py | general | mech-check |

Consolidation note: `consolidate_findings.py` merged row 1 by citation-suffix stripping. No Blake finding matched a settled ledger entry, so the `--ledger-dismiss BLAKE` filter dismissed nothing.

## Alice

Findings: R1, R2 (see the table).

Checks she ran:
- Prior R2 and R4 (module naming) are resolved. Both renames are 100% similarity, so no test body changed.
- `test_target_snapshot_gitdir_limits.py` is 568 lines and `test_target_snapshot_repo_state.py` is 504 lines, both under 800. Module docstrings describe the new topics.
- `rg` found no remaining reference to `test_target_snapshot_perf` or `test_target_snapshot_ignored` outside `docs/dev/project-management` and `docs/dev/tmp`. CI workflows, `dev/` and `conftest.py` carry no module-name references. A `snapshot_fixtures` control search returned hits, so the empty results are valid.
- Settled items R3, R5 and R6 of cycle 1 are not re-raised. The two [MECH] fail-first lines are expected for a 100%-similarity rename and are not defects.
- The rest of the diff is autopilot metrics, ledger and review records; it regresses nothing.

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

Findings: R1, R2, R5, R6 (see the table).

Evidence he recorded: an `ast` comparison of the old modules at `7d17314^` against the five current modules found no differing test body and no duplicate; only `STAGED` and `_commit_gitignore` moved, into `snapshot_fixtures.py:40` and `:218`, a 7-line helper change. The saved before list (`docs/dev/tmp/00043-collected-before.txt`) and a fresh `pytest --collect-only` both hold 302 entries and sort equal. Line counts are 606, 540, 568, 721 and 504 against an 800 cap. `dev/bin/release-checks`, `.github` and `dev` name no old module. Only test files and `snapshot_fixtures.py` changed under `skills/`, so no CHANGELOG entry is due. The gate log shows ruff format and check clean with 300 passed and 2 skipped (302 tests, matching the before collect). He did not rerun the full suite.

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
B15: fail
B16: pass
B17: pass
B18: pass
B19: pass

## Bob

Findings: R1, R3, R4 (see the table).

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

FIX:
- Restore tests remain under an unrelated filename — skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py:65 — Move both tests and their required imports to the compare module.
- Successful dispatches appear twice — docs/dev/project-management/autopilot/dispatch-metrics.jsonl:925 — Keep one completion per dispatch ID in both copies of the log.

VERIFY:
- The acceptance record lacks comparable measurements and the required commit evidence — Run the same full pytest selection at `de068db46bfd` and `049b2facc`, compare collected function names and parameter IDs, and record pass counts, skip counts, and wall time for both runs. Check `git show -s --format=%B 7d17314` for the required counts. If the commit message stays as written, record an explicit exception to that requirement. (Not queued: the item names a multi-command procedure, not one runnable command, so it stays an ordinary finding — R1.)

KNOWN:
- (none)

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Carl

Backend: copilot, model gemini-3.8-flash. No issues found.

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

Verdict: 8 findings
Tests: 300 passed, 0 failed, 2 skipped (suite run this cycle)
