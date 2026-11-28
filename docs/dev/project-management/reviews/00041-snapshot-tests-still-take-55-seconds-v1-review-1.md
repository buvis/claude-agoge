---
prd: docs/dev/project-management/prds/wip/00041-snapshot-tests-still-take-55-seconds-v1.md
review: 1
date: 2026-11-28
head_sha: b3c4f3140ffeb4c7843a67462fc472064ad835ac
codex_thread_id: 01a22456-1bbb-75e2-adc4-05b96272e80e
reviewers: alice,blake,bob,carl
agents:
  alice: available
  blake: available
  bob: available
  carl: available
dispatch_rows:
  bob: 90b9f386
  carl: 1dacac17
---

# Review: 00041-snapshot-tests-still-take-55-seconds-v1

Diff range: `3801ea51c40fb567e1306e9a4f0c6df454932b9e..b3c4f3140ffeb4c7843a67462fc472064ad835ac`

codex_rung_guard: not fired

pack: ok

## Review Summary

Reviewed: 2 completed tasks
PRDs checked: 00041-snapshot-tests-still-take-55-seconds-v1

### Agent Status

- Alice: ✅ Available (consensus lens)
- Blake: ✅ Available (blind lens, PRD-only)
- Bob: ✅ Available (codex, doubt lens D1-D5 + de-slop)
- Carl: ✅ Available (gemini via copilot backend)

Mechanical checks: no tautological test shapes found (0 test functions in the
diff); fail-first replay skipped (the diff touches no test function).

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/4] | 🔴 | The PRD's must-have of at least 25% lower wall time is not met on a like-for-like rerun, and the commit's "33%" claim rests on a baseline neither reviewer could reproduce. The commit message compares 73-74 s against a "110.58 s baseline", but the PRD's Problem section puts the baseline at 55 s. Alice ran the pre-change tree (3801ea5) and HEAD back to back on this machine: pre-change 81.71 s and 75.50 s, HEAD 70.06 s and 62.15 s, a cut of about 14-18%, with 300 passed and 2 skipped in every run. Blake's narrow per-file runs show 6-9%. The PRD says that if 25% is not reachable, the build must stop after the profile task and close the PRD with the evidence. Either find a larger cost (the git subprocesses inside target_snapshot.py are still untouched) or record these numbers and close | skills/run-agoge/scripts/snapshot_fixtures.py:111 | 2 | ALICE, BLAKE |
| R2 | [1/4] | 🟠 | The profile misattributes the cost. The T1 commit calls select.poll "process wait on the spawned python + git children" and only counts it against the python start. Git children wait inside target_snapshot.py and in the fixture helpers, and they still run unchanged. The change removed only the python interpreter start. The profile did not separate python-start cost from git-subprocess cost, though the PRD said git may cost more. This explains why the measured gain is small. The PRD's alternative (drop repeated git calls, or share read-only snapshots) was not tried. | skills/run-agoge/scripts/target_snapshot.py:1 | 1 | BLAKE |
| R3 | [1/4] | 🟠 | The timeout-only routing moves the stale snapshot version test off the real CLI. Its exit-code and output assertions now inspect `main()` and `StringIO`, so that test can pass if the script entry point mishandles exit code 2 or stderr. Keep this case on the subprocess path and explicitly retain one subprocess test per CLI verb. | skills/run-agoge/scripts/test_target_snapshot.py:747 | 2 | BOB |
| R4 | [1/4] | 🟡 | The first task's profile does not support its conclusion. It names `select.poll` waiting on children as the top cost (1.403 s of 1.661 s) and attributes it to the spawned python. That wait also covers the git children each snapshot run starts, and the PRD's Problem section warns about this. The fix only removes the python spawn, which is why the gain is small. Re-profile with a split between python-start wait and git wait before choosing the cut | skills/run-agoge/scripts/snapshot_fixtures.py:128 | 1 | ALICE |
| R5 | [1/4] | 🟡 | `_run_inprocess` does not match what `_run_subprocess` does for argparse errors. `target_snapshot.main` calls `parser.parse_args`, which raises `SystemExit` on bad arguments. In-process that exception passes through the `finally` block and aborts the test, where the subprocess path returned exit code 2 with stderr. No current test passes bad arguments, so nothing fails today, but a future test that expects exit 2 would break in a confusing way. Catch `SystemExit` and map it to `returncode = exc.code`, or document that the in-process path covers valid arguments only | skills/run-agoge/scripts/snapshot_fixtures.py:130 | 2 | ALICE |
| R6 | [1/4] | 🟡 | PRD Solution step 3 asks for a comment on each test that stays on the subprocess path, saying why. The only explanation is the `_run` docstring (a `timeout` means a real process boundary). The timeout-using tests carry no comment, for example test_target_snapshot.py:900, test_target_snapshot_state.py:224 and test_target_snapshot_programs.py:709. This is a weak partial compliance. | skills/run-agoge/scripts/snapshot_fixtures.py:137 | 2 | BLAKE |
| R7 | [1/4] | 🟡 | Replace `_InProcessResult` with `subprocess.CompletedProcess` using the same argv as the subprocess path. Both paths already provide the return code and captured streams. | skills/run-agoge/scripts/snapshot_fixtures.py:89 | 2 | BOB |
| R8 | [1/4] | 🟡 | The in-process runner docstring claims it removes Git fork costs and restores the caches. Git still runs in subprocesses, and the runner clears both caches. Correct the docstring to match the code. | skills/run-agoge/scripts/snapshot_fixtures.py:111 | 2 | BOB |
| R9 | [1/4] | 🟡 | The release check records 300 passed, 0 failed, and 2 skipped. The supplied evidence lacks the baseline counts, per-test profile, and same-machine timings required to establish the 25% reduction. | N/A | general | BOB |
| R10 | [1/4] | 🟡 | The mechanical replay skipped this diff because it changes a shared fixture. Supply the PRD-required mutation replay for the tests whose execution path changed. | skills/run-agoge/scripts/snapshot_fixtures.py:137 | 2 | BOB |
| R11 | [1/4] | ⚪ | In-process results hold the raw `StringIO` text. The subprocess path went through `text=True` decoding of real file descriptors, so stdout and stderr encoding behaviour (for example surrogate-escaped paths in messages) is no longer exercised outside the two timeout-guarded subprocess tests. This is acceptable under the PRD's "keep one subprocess test per CLI verb" rule, but the comment in `_run` could name that trade-off | skills/run-agoge/scripts/snapshot_fixtures.py:144 | 2 | ALICE |

Consolidation note: `consolidate_findings.py` merged R6's citation with
`snapshot_fixtures.py:111` after suffix stripping; the two findings are
distinct and are kept as separate rows here.

## Alice

Consensus lens, implementation-aware. Alice reran the pre-change tree and HEAD
back to back on the same machine and measured a 14-18% cut, not the claimed
33%; she treats the unmet 25% must-have as her top finding (R1, 🟠 in her own
output, raised to 🔴 by Blake's agreement). Her other findings: the T1 profile
does not support its conclusion (R4), `_run_inprocess` diverges from the
subprocess path on argparse `SystemExit` (R5), and the in-process results hold
undecoded `StringIO` text (R11).

Rubric verdicts: R1 pass, R2 pass, R3 pass, R4 pass, R6 pass, R7 pass, R8 pass,
R9 fail, R10 pass, R11 pass, R12 pass, R13 pass.

## Blake

Blind lens, PRD-only. Blake located the code himself and ran narrow per-file
comparisons (6-9% faster per file; the profile's worst-case test got 0.09 s
slower). He rates the unmet 25% requirement 🔴 CRITICAL (R1) and the profile
misattribution 🟠 (R2). He also reports partial compliance with PRD Solution
step 3 (R6) and the missing in-process argparse coverage, and confirms
isolation is sound: cwd, `os.environ` and both caches restored in `try/finally`,
pass/skip counts matching at 300 passed and 2 skipped, and no CHANGELOG entry
as required. He did not run the Test Strategy's revert-one-fix mutation check
and notes the commit does not show it was done.

Rubric verdicts: B1 fail, B2 pass, B3 pass, B4 fail, B5 pass, B6 pass, B7 pass,
B8 pass, B9 pass, B10 pass, B11 pass, B12 pass, B13 pass, B14 pass, B15 fail,
B16 pass, B17 pass, B18 pass, B19 pass.

## Bob

Doubt lens (codex, static-only sandbox) plus de-slop. He flags the stale
snapshot version test losing its process boundary (R3, 🟠), two de-slop items
(`_InProcessResult` duplicating `subprocess.CompletedProcess`, R7; the
in-process runner docstring misstating git and cache behaviour, R8), and two
evidence gaps (R9, R10).

FIX:
- The stale-version test lost its process boundary — `skills/run-agoge/scripts/test_target_snapshot.py:747`
- Custom result wrapper duplicates the standard library type — `skills/run-agoge/scripts/snapshot_fixtures.py:89`
- Runner docstring misstates subprocess and cache behavior — `skills/run-agoge/scripts/snapshot_fixtures.py:111`

VERIFY:
- Performance acceptance evidence is missing from the review pack — check the
  implementation commit message for the top three measured costs per profiled
  test and `--durations=15` results, then compare same-machine
  `dev/bin/release-checks` baseline and revised wall times and pass/skip counts.
  (not queued: command shape — the item names a multi-step comparison, not one
  runnable command.)
- Converted tests lack mutation replay evidence — list the tests routed through
  `_run_inprocess`, reverse a known fix each test is meant to catch, and run
  each by pytest node ID against the mutation and then against the restored
  code. (not queued: command shape — multi-step, not one runnable command.)

KNOWN:
- (none)

Rubric verdicts: R1 pass, R2 pass, R3 pass, R4 fail, R6 pass, R7 pass, R8 pass,
R9 fail, R10 pass, R11 pass, R12 pass, R13 pass.

Doubt rubric verdicts: D1 pass, D2 pass, D3 pass, D4 pass, D5 pass.

## Carl

Frontend & design specialist on the gemini lane (copilot backend). Carl's
sandbox denied several direct reads and the suite run, so he reviewed through
`git show` and the staged diff. He reports no issues.

`[CARL] ✅ No issues found`

Rubric verdicts: R1 pass, R2 pass, R3 pass, R4 pass, R6 pass, R7 pass, R8 pass,
R9 pass, R10 pass, R11 pass, R12 pass, R13 pass.

Verdict: 11 findings
Tests: 300 passed, 0 failed, 2 skipped (reused from last-verification.json at 9316475)
