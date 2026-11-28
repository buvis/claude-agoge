---
prd: docs/dev/project-management/prds/wip/00043-split-oversized-snapshot-test-modules-v1.md
review: 1
date: 2026-11-29
head_sha: f91f77d81c6651e646c8447ecb9cee6f6ec3d765
codex_thread_id: 01a2247f-9697-7321-9e50-abf519267f78
reviewers: alice,blake,bob,carl
agents:
  alice: available
  blake: available
  bob: available
  carl: available
dispatch_rows:
  bob: 319162f3
  carl: f03ba3c6
---

# Review: 00043-split-oversized-snapshot-test-modules-v1

Diff range: `de068db46bfd3c0f536b081accfda99ce9d935dc..f91f77d81c6651e646c8447ecb9cee6f6ec3d765`

codex_rung_guard: not fired

pack: ok

## Review Summary

Reviewed: 2 completed tasks
PRDs checked: 00043-split-oversized-snapshot-test-modules-v1
Full review (cycle 1), diff scoped to the PRD's whole work range.
Mechanical checks: 0 tautological-shape findings over 87 test functions; fail-first replay skipped (the renamed modules do not exist at the base commit — expected for a pure file split).
Carl backend: copilot.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [3/4] | 🟠 | Task 1 acceptance not met. The counts (293 collected, pass/skip) were to be in the commit message of the split task, but commit 7d17314 has only a subject line and no body. The wall time before and after, which the PRD Risk and Task 2 require, is also not reported in the commit. I found no wall-time figure in docs/dev/tmp either. The after-split run is 139 passed, 2 skipped in 61s for the five snapshot modules. | N/A | 2 | BLAKE, BOB, CARL |
| R2 | [3/4] | 🟡 | Module `test_target_snapshot_perf.py` is a loose topic name. It holds restore-command, git-dir special-file, large-file RSS and ignored-listing-cap tests, so "perf" does not describe all of them. `test_target_snapshot_ignored.py` likewise holds config, worktree, gitdir and submodule tests. The PRD only asks for "by topic", so this is a naming nit and not a defect. | skills/run-agoge/scripts/test_target_snapshot_perf.py:1 | 2 | ALICE, BOB, CARL |
| R3 | [3/4] | ⚪ | `test_new_commit_on_current_branch_is_one_ref_violation_with_commit` is 65 lines (mechanical facts block). It was moved unchanged. The PRD forbids body edits, so it is not a defect of this diff, but it still breaks the 50-line function cap. | skills/run-agoge/scripts/test_target_snapshot_compare.py:189 | 2 | ALICE, BOB, CARL |
| R4 | [2/4] | 🟡 | The `ignored` module also holds config, worktree, gitdir, and submodule tests. Rename it to `test_target_snapshot_repo_state.py` so the filename covers those tests. | skills/run-agoge/scripts/test_target_snapshot_ignored.py:1 | 2 | BOB, CARL |
| R5 | [1/4] | ⚪ | The fail-first replay was skipped ("file not found" for the renamed module at the base commit). The skip is expected for a pure file split and not a test gap. I checked the intent directly. An AST comparison of every top-level function, class and assignment between de068db and HEAD found no changed, missing or duplicated definitions. The only differences are the new `_commit_gitignore` helper and the `STAGED` constant, both moved into `snapshot_fixtures.py` and imported by the modules that use them. | N/A | 2 | ALICE |
| R6 | [1/4] | ⚪ | The module-scoped template fixture now builds once in each of five modules instead of three. The PRD asked for this to be measured and reported, and I could not find that measurement. | skills/run-agoge/scripts/conftest.py | 2 | BLAKE |

Consolidation note: `consolidate_findings.py` merged rows 2 by citation-suffix stripping, and reported one unparsed Blake evidence line (an all-clear evidence bullet, not a finding).

## Alice

Findings: R2, R3, R5 (see the table).

Checks she ran:
- Collected tests: 112 at `de068db` for `test_target_snapshot.py` plus `test_target_snapshot_state.py`, and 112 at HEAD across the four new modules. Names and parameter ids identical, same order. Full-suite collection at HEAD is 302.
- The four new modules: 110 passed, 2 skipped in 41.98s. Both skips are the macOS non-UTF-8 filename guard.
- Line counts: compare 606, fingerprint 540, ignored 504, perf 568; unchanged programs 721. All at or under 800.
- No unused imports; no CI, `dev/` or CHANGELOG reference to the old module names.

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

## Blake

Findings: R1, R6 (see the table), plus an all-clear evidence block: line counts at most 800, old modules gone, every snapshot test id matching by function name and param id, an AST comparison showing no changed test bodies (only `STAGED` and `_commit_gitignore` moved into `snapshot_fixtures.py`), `ruff format --check` and `ruff check` passing, and no CHANGELOG entry needed for a test-only change.

B1: fail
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

Findings: R1, R2, R3, R4 (see the table).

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
R12: fail
R13: pass

FIX:
- Module name omits most repository state topics — skills/run-agoge/scripts/test_target_snapshot_ignored.py:1 — Rename the file to `test_target_snapshot_repo_state.py`.
- Restore tests sit in the performance module — skills/run-agoge/scripts/test_target_snapshot_perf.py:65 — Move both restore tests and their required imports to the compare module.

VERIFY:
- Acceptance evidence is missing from the review record — Compare sorted `pytest --collect-only -q` results at `de068db46bfd` and `f91f77d` by function name and parameter ID. Compare pass and skip counts from full suite runs in the same environment, verify those counts are in the split commit message, and record both suite wall times. (Not queued: the item names a multi-command procedure, not one runnable command, so it stays an ordinary finding — R1.)

KNOWN:
- The existing 65-line ref-violation test exceeds the function limit — Splitting it would change a test body, which this PRD requires preserving.

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Carl

Backend: copilot. Findings: R1, R2, R3, R4 (see the table).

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
R12: fail
R13: pass

Verdict: 6 findings
Tests: 300 passed, 0 failed, 2 skipped (suite run this cycle)
