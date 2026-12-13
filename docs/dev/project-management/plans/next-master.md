1. Walk the agoge findings. DONE 2026-12-11.
   1. agoge-2026-11-25.md: 15 accepted, 3 rejected. PRDs 00048-00058.
   2. agoge-2026-11-29.md: 12 accepted, 1 rejected. PRDs 00059-00065, plus a depth test added to 00057. Findings 1, 5 and 6 got the 1.1 decisions.
   3. Finding 4 became PRD 00060. It closes 00041 and 00045. No second PRD. See 2.1.
2. Triage the deferred items (Session B, fresh session, no parallel step now) DONE 2026-12-13.
   1. /autopilot:run-autopilot review-batch  (batch 202611282324). Five items are in prds/hold/: 00041, 00043, 00045, 00046, 00047.
      - 00041 + stub 00045: confirm "closed by PRD 00060". Do not write a second PRD. Do not close them by hand: 00060 moves them to done/ when it drains in step 3.
      - 00043 + stubs 00046, 00047: close (recommended). The split is complete: 302 tests collect, and the largest module has 721 lines.
      - 00044 test question: accept the assumption that was recorded.
      - Result: prds/hold/ holds no file once 00060 has drained.
   2. Make sure that git status shows a clean tree before step 3.
>>> 3. Drain the backlog: autoclaude (18 PRDs, 00048-00065; it drains them, then runs agoge, which writes a new report)
   - Order: 00051 after 00048, and 00062 after 00058.
   - 00056 and 00060 route to the solo lane. The other 16 go to fast-track.
4. Repeat steps 1-3 on the new report and batch until a walk accepts no finding and prds/backlog/ stays empty
5. Release
   1. git push, then wait for CI to pass on macOS and Ubuntu. Run 48729334818 (b4f135b, 2026-12-11) was green; the 18 PRDs of step 3 have not run in CI yet.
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
