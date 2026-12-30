Scope: Finish Agoge QA findings and the QA process cleanup, then release the next minor version.

1. Walk the agoge findings. DONE 2026-12-11.
   1. agoge-2026-11-25.md: 15 accepted, 3 rejected. PRDs 00048-00058.
   2. agoge-2026-11-29.md: 12 accepted, 1 rejected. PRDs 00059-00065, plus a depth test added to 00057. Findings 1, 5 and 6 got the 1.1 decisions.
   3. Finding 4 became PRD 00060. It closes 00041 and 00045. No second PRD. See 2.1.
2. Triage the deferred items (Session B, fresh session, no parallel step now) DONE 2026-12-13.
   1. /autopilot:run-autopilot review-batch (batch 202611282324). PRDs 00041 and 00045 are in hold. PRDs 00043, 00046, and 00047 are in done.
      - 00041 + stub 00045: confirm "closed by PRD 00060". Do not write a second PRD. Do not close them by hand: 00060 moves them to done/ when it drains in step 3.
      - Closed 00043 and stubs 00046 and 00047. The split is complete: 302 tests collect, and the largest module has 721 lines.
      - 00044 test question: accept the assumption that was recorded.
   2. Make sure that git status shows a clean tree before step 3.
3. Drain batch 202612131002 and capture the Agoge report DONE 2026-12-23.
   The batch completed 11 PRDs on 2026-12-23. The backlog and work in progress are empty.
   PRDs 00051 and 00053 stalled and are in hold. The five holds from `meta/snapshot-threat-model.md` still apply.
   - [x] Clear the lane pause for PRD 00048 with attended Resume (`9027829`).
   - [x] Restart Autocodex on the full lane. The build reached Phase 0 and paused at the host task-tool check (`8c75b49`).
   - [x] Scope PRD 00048 to inert regression tests (`ae37ded`).
   - [x] 2026-12-22: move the aegis pin to 0.5.0 and clear the Autocodex task-tool pause.
   - [x] Verify that the batch drained and wrote `audit-results/agoge-2026-12-23.md` (`4cde830`, `7aa424a`).
   - [x] Verify that 00048 is in done and that 00060 moved 00041 and 00045 to done.
>>> 4. Walk the December 23 Agoge report and complete the accepted work
   Use Codex in a fresh session to walk `audit-results/agoge-2026-12-23.md` from disk. Record decisions and file PRDs for accepted findings.
   Run approved PRDs through Autopilot on a verified Codex host. Check the controller and task tools before starting.
   Keep lane selection in Autopilot and run completion review in a fresh session with the full required roster.
   For Anthropic reviews, use Kiro or Copilot with the required model tier and effort. Verify the backend and model.
   If a required controller or reviewer is unavailable, pause the affected PRD and continue independent work.
   Walked 2026-12-30. See the report minutes for 14 accepted, 1 deferred and 2 rejected findings.
   The runner owns execution in steps 5-18. Check each PRD in prds/done with its review and test evidence.
   Keep 00051, 00053, 00054, 00057, 00058, 00061 and 00063 held. Their blockers remain.
   Preflight at 18:14 CET: Autopilot 0.10.0, 8 controller tests and 52 task tests passed.
   drive-autopilot prepare returned build and zero pending custody for 00066-00079. No PRD started.
   The installed classifier preview returned solo for 00073 and 00074. All 12 fast-track cards rendered.
   The runner must verify Codex at each start. The PRD launcher defaults to Claude outside a limit.
   Kiro listed claude-opus-5.5 (configured xhigh). Copilot was held. Recheck before dispatch.
   Require review receipts for the actual backend, model and effort. A model listing proves no review.
   If a lane cannot hand off to fresh review, pause that PRD. See autopilot/reports/00048-host-lane-pause.md.
5. Run PRD 00066 on Codex. Stop lazy fetches during target checks
   run: prd 00066
6. Run PRD 00067 on Codex. Fail on unreadable Git directories
   run: prd 00067
7. Run PRD 00068 on Codex. Check files in nested checkouts
   run: prd 00068
8. Run PRD 00069 on Codex. Check tracked files hidden by index flags
   run: prd 00069
9. Run PRD 00070 on Codex. Detect edits to saved snapshots
   run: prd 00070
10. Run PRD 00071 on Codex. Avoid false ignored directory removals
   run: prd 00071
11. Run PRD 00072 on Codex. Stop on unreadable PRD archives
   run: prd 00072
12. Run PRD 00073 on Codex. Document the ignored removal limit
   run: prd 00073
13. Run PRD 00074 on Codex. Fix direct install and update instructions
   run: prd 00074
14. Run PRD 00075 on Codex. Detect executable changes to hooks and tracked files
   run: prd 00075
15. Run PRD 00076 on Codex. Reject invalid --allow components
   run: prd 00076
16. Run PRD 00077 on Codex. Explain invalid --allow paths
   run: prd 00077
17. Run PRD 00078 on Codex. Refuse symlinked PRD archives
   run: prd 00078
18. Run PRD 00079 on Codex. Preserve Unicode separators in ref names
   run: prd 00079
19. Make each QA lane stop the processes that it starts
   Why: on 2026-12-27 a heidi fuzz test of claude-aegis ran generated endless shell loops. The QA run was stopped (rc 143), and about 90 shells kept running for 8 hours.
   They held the load at about 60. Time tests then failed in claude-aegis, and another session reported a failed gate in agent-skills.
   Do: add a rule to the lane prompt in `skills/run-agoge/SKILL.md`. Generated commands run with a time limit, in a process group of their own, and the lane kills the group at the limit.
   Do: before the report, the run looks for processes with a working folder below its scratch root and stops them.
   Check: a lane that starts an endless loop leaves no process behind, also when the run itself is stopped.
   Order: before the release, because the loops use the released plugin.
20. Run live Agoge QA and repeat triage until the backlog stays empty (waiting for Claude Code)
   Wait check: ask: Start an authorized Claude Code session. Confirm that Agoge is loaded and specialist dispatch is available.
   Run `/run-agoge` in a live Claude Code session with Agoge and its specialist dispatch available.
   Verify the process cleanup from step 19. Walk each new report and complete accepted PRDs until a walk accepts no finding and the backlog stays empty.
21. Release
   1. git push, then wait for CI to pass on macOS and Ubuntu on the release candidate.
   2. dev/bin/release minor  (snapshot format version 5 breaks old snapshots; PRD 00056 rewords the CHANGELOG entry for this, so check the [Unreleased] text before you tag)
      - The script needs buvis/claude-plugins beside this repo, and it pushes the marketplace. If the push fails in the sandbox, run it outside the sandbox.

Parallel: nothing now. If two sessions commit at the same moment, git can show an index.lock error. Then run the commit again.

Keep: .claude/CLAUDE.md stays as a local, untracked file until the installed autopilot plugin is newer than 0.10.0.

Done since the old plan (dropped): the 15 deferred items of batch 202611232314 (triaged 2026-11-25,
3801ea5); stub 00042 (merged into 00041); the 132 commits (pushed 2026-11-25) and the 39 after them
(pushed 2026-12-11, 3a25f62); the 4 wrapper files (committed); the 00039 waiver (uv run ruff, no
action); both agoge walks and the capsule CI claim (11-29 finding 15).
