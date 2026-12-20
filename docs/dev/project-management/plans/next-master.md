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
>>> 3. Drain the backlog with Autocodex
   There are 13 active PRDs in the 00048-00065 range. PRD 00048 is in wip. The other 12 are in backlog.
   PRDs 00054, 00057, 00058, 00061, and 00063 are on hold as recorded in `meta/snapshot-threat-model.md`. PRD 00062 can proceed while 00058 is on hold.
   - [x] Clear the lane pause for PRD 00048 with attended Resume (`9027829`).
   - [x] Restart Autocodex on the full lane. The build reached Phase 0 and paused at the host task-tool check (`8c75b49`).
   - [ ] Define a patch-only scope for PRD 00048, then resolve the host task-tool check before resuming.
     PRD 00048 now uses inert regression tests (`ae37ded`).
     Host contract patch awaits warrant approval (`11ef5167d816a3ea3f741d5ee90d9e3d`). Verify the patch before attended Resume.
   - [ ] Complete 00048 before 00051. Keep completion review in a fresh session.
   - [ ] After 00060 closes, verify that 00041 and 00045 are in done.
   - [ ] Verify that the batch drains and agoge writes a new report before step 4.
4. Repeat steps 1-3 on the new report and batch until a walk accepts no finding and prds/backlog/ stays empty
5. Release
   1. git push, then wait for CI to pass on macOS and Ubuntu. Run 48729334818 (b4f135b, 2026-12-11) was green. Wait for CI on the changes from step 3.
   2. dev/bin/release minor  (snapshot format version 5 breaks old snapshots; PRD 00056 rewords the CHANGELOG entry for this, so check the [Unreleased] text before you tag)
      - The script needs buvis/claude-plugins beside this repo, and it pushes the marketplace. If the push fails in the sandbox, run it outside the sandbox.

Parallel: nothing now. If two sessions commit at the same moment, git can show an index.lock error. Then run the commit again.

Keep: .claude/CLAUDE.md stays as a local, untracked file until the installed autopilot plugin is newer than 0.10.0.

Done since the old plan (dropped):
- The 15 deferred items of batch 202611232314: triaged on 2026-11-25 (3801ea5)
- Stub 00042: merged into 00041
- The 132 commits: pushed on 2026-11-25. The 39 commits since: pushed on 2026-12-11 (3a25f62)
- The 4 uncommitted wrapper files: committed, and the tree is clean
- The 00039 waiver (uv run ruff): information only, no action
- Both agoge walks, and the capsule CI claim (11-29 finding 15)
