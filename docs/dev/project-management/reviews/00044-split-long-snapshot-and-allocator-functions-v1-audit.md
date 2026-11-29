# Decision Audit Log: 00044-split-long-snapshot-and-allocator-functions-v1

PRD: `00044-split-long-snapshot-and-allocator-functions-v1.md`
Started: 2026-11-29T00:53:41Z
Completed: 2026-11-29T00:53:41Z
Autonomous: 9  |  Deferred: 0  |  Doubts: 0

### [autonomous] 2026-11-29T00:53:41Z

**Decision**: R1: take_snapshot reorders its git calls (for-each-ref and submodule recursion moved after the untracked and ignored scans, into the dict literal), against the PRD Risk section

**Choice**: auto-fix: restore the original call order with named locals before the dict literal

**Rationale**: 3/4 consensus; fix is a statement reordering with no signature, type or schema change

### [autonomous] 2026-11-29T00:53:41Z

**Decision**: R2: _open_backlog_dir_fd leaks dir_fd when realpath, commonpath, fstat or stat raises, where the original claim() closed it in one finally

**Choice**: auto-fix: close the fd on every exceptional exit

**Rationale**: 3/4 consensus; clear mechanical fix restoring the original try/finally guarantee

### [autonomous] 2026-11-29T00:53:41Z

**Decision**: R3, R4, R5, R6, R7 and R8: six single-voice [1/4] medium and low findings from this cycle

**Choice**: discard, recorded in the settled-decisions ledger

**Rationale**: single-voice Medium or Low is discarded by the decision gate; R6 is additionally already satisfied by the reproduced baseline counts, R7 is pinned by the existing fixture suite, and R8 is out of this PRD's scope by the reviewer's own words

### [autonomous] 2026-11-29T00:53:41Z

**Decision**: take_snapshot changes the order of its git calls, which the PRD's Risk section names as the thing to avoid. The original ran symbolic-ref, rev-parse, for-each-ref, worktree list, then the submodule recursion (ls-files --stage plus recursive take_snapshot), untracked, ignored, and finally the dict's config, index, dirty and gitdir. The new code runs symbolic-ref, rev-parse, worktree list, untracked, ignored, and then evaluates refs, config, submodules and index inside the dict literal. for-each-ref moves after the untracked and ignored scans. The submodule recursion moves after the parent's untracked and ignored scans and after config. Snapshot JSON for a quiet repo stays the same, but which Fail surfaces first on a broken repo can change, and a repo changing mid-snapshot is now sampled at different points. The fix is to compute refs and submodules as named locals in the original order, before untracked, and keep the dict literal free of side-effecting calls.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-11-29T00:53:41Z

**Decision**: _open_backlog_dir_fd leaks dir_fd on any exception other than the two SystemExit paths it closes explicitly. The original wrapped the realpath, commonpath, fstat and stat checks in try/finally with os.close(dir_fd). os.stat(resolved_backlog) can raise FileNotFoundError or OSError if the directory is swapped or removed after the open. os.path.commonpath can raise ValueError. Either one now leaks the fd, because claim() only enters its try/finally after this helper returns. The fix is to wrap the checks in try/except BaseException with os.close(dir_fd) and a re-raise, or to use try/finally with a success flag. This is a small behavior change, and the PRD requires none.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-11-29T00:53:41Z

**Decision**: R1 cycle 2: take_snapshot evaluates _gitdir_files before the untracked fingerprint comprehension, inverting the original order of two non-git steps and changing which Fail surfaces first

**Choice**: auto-fix

**Rationale**: medium with a clear mechanical fix (hoist untracked_fingerprints to a local before gitdir); 2/4 consensus, swept by the tail sweep

### [autonomous] 2026-11-29T00:53:41Z

**Decision**: R2 cycle 2: full-suite pass/skip counts not compared to the baseline because the gate block reported counts unavailable

**Choice**: discard

**Rationale**: single-voice; and answered this cycle - the full suite ran at HEAD 9b2ceab with 300 passed, 2 skipped, identical to the dd10e909 baseline

### [autonomous] 2026-11-29T00:53:41Z

**Decision**: R3 cycle 2: _open_backlog_dir_fd uses except BaseException instead of the original single try/finally

**Choice**: discard

**Rationale**: single-voice; the reviewer itself judges it behavior-equivalent and in scope - it is the cycle 1 R2 fd-leak fix this gate asked for

### [autonomous] 2026-11-29T00:53:41Z

**Decision**: The R1 rework moved `_gitdir_files(repo)` out of the dict literal, so it now runs before `untracked_fingerprints`. In the original, the fingerprint comprehension ran first, then gitdir. No git call moves, because `_fingerprint` only stats and reads files. But when both steps would raise `Fail` (an unreadable untracked file and a failing gitdir walk or rev-parse), a different reason now surfaces first. Fix: compute `untracked_fingerprints = {path: _fingerprint(repo, path) for path in untracked}` as a local before `gitdir = _gitdir_files(repo)`, then use it in the dict. This restores the original order exactly and keeps `take_snapshot` under 50 lines (now 39).

**Choice**: auto-fixed

**Rationale**: fixed by review-close
