---
design: skip
default_model: opus
model_tier_rationale: a race-safe open with an identity check and two tests that fake a race and a hang without hanging the suite
---
# A snapshot can hang forever: a file swapped for a fifo mid-read, or a git call that blocks

Source: agoge run 2026-11-25, findings 5 and 9 of 18 (MEDIUM and LOW, verified, lane trudy), `docs/dev/project-management/audit-results/agoge-2026-11-25.md`. Decision: finding 5 accepted, option 1 (open safely and verify); finding 9 accepted, option 1 (timeout on `_run_git`); the human approved them as one cluster. Also decides finding 1 of `agoge-2026-11-29.md` (repeat of finding 5).

## Problem

`_fingerprint` in `target_snapshot.py` calls `os.lstat`, sees a regular file, then calls a blocking `open()`. If the path became a fifo in between, the open waits forever for a writer. The same function reads git-dir, untracked and dirty files. A process that runs beside the master can stall its integrity check, so the whole agoge run stalls.

`_run_git` calls `subprocess.run` with no timeout. A target whose `include.path` points at a fifo makes git block forever, and the master waits with it. Plain git hangs the same way, but agoge then never finishes.

## Solution

1. In `_fingerprint`, after the `lstat` has shown a regular file, open with `fd = os.open(full, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)`. `FileNotFoundError`, or an `OSError` with `errno.ELOOP` (a symlink swapped in), returns `"absent"`. `PermissionError` keeps today's `Fail(f"cannot read {path}: permission denied")`. Then `fst = os.fstat(fd)`: if `not stat.S_ISREG(fst.st_mode)` or `(fst.st_dev, fst.st_ino) != (st.st_dev, st.st_ino)`, close the fd and return `f"special:{stat.S_IFMT(fst.st_mode):o}"`. Otherwise read through `os.fdopen(fd, "rb")` exactly as today (whole file, or the sampled head and tail above `SAMPLE_ABOVE`). The fd is closed on every path.
2. Add the module constant `GIT_TIMEOUT = 300` (seconds; `# ponytail: fixed bound, a guess with no data for huge repos`). `_run_git` passes `timeout=GIT_TIMEOUT` to `subprocess.run`, and turns `subprocess.TimeoutExpired` into `Fail(f"git {args[0]} timed out after {GIT_TIMEOUT} s")`. `subprocess.run` kills the child on timeout.
3. Module docstring: add "Every git call has a 300-second timeout; a call that runs past it makes `snapshot` and `compare` exit 2."

## Requirements

### Must have
- A file that `lstat` saw as regular but that is a fifo by the time it is opened fingerprints as `special:10000` without blocking.
- A target whose `include.path` is a fifo makes `snapshot` exit 2 with the one stderr line `target_snapshot: git config timed out after <GIT_TIMEOUT> s`.
- Every existing fingerprint test passes, with the same fingerprint values.
- `CHANGELOG.md` `[Unreleased]` `### Fixed`: `- **run-agoge**: target snapshot no longer hangs when a file turns into a fifo while it is read, or when a git call blocks (for example on a config include that is a fifo); a git call that runs past 300 seconds exits 2`.

### Nice to have
- None.

## Implementation

### Module: bounded reads
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_fingerprint.py`, `skills/run-agoge/scripts/test_target_snapshot_programs.py`, `CHANGELOG.md`
- **Responsibility**: no snapshot step can block forever.
- **Exports**: new module constant `GIT_TIMEOUT`.
- New symbols: `test_fingerprint_does_not_hang_when_file_becomes_fifo_after_lstat`, `test_git_call_blocked_on_fifo_include_times_out`, `GIT_TIMEOUT`
- **Risk**: a very large repo could need more than 300 s for one git call; the bound is a guess. A regular file replaced by another regular file between `lstat` and `open` now reads as `special:100000`, so compare reports it as changed; that is correct, since it did change.

### Dependencies
- bounded reads: No dependencies (foundation)

## Test Strategy

Neither test may hang the suite if the fix is missing. The fifo test runs `_fingerprint` in a daemon thread and joins with a 5 s timeout; if the thread is still alive, it opens the fifo's write end with `O_WRONLY | O_NONBLOCK` to release the blocked open, joins, and fails with "hung". The timeout test sets `GIT_TIMEOUT` to 2 with `monkeypatch`, runs `snapshot` in process through `_run` in a daemon thread, joins with a 15 s timeout, and on a hang releases git by opening the fifo's write end, then fails. Evidence from the run:

```
A swapper loop on `race/.git/agoge-swap` gave `ok=39 hang(timeout 5s)=1` in run 1 and
`ok=7 hang=1` in run 2. The traceback stopped at `_fingerprint` line 342,
`with open(full, "rb")`.

`mkfifo incfifo/.git/inc.fifo; git config include.path inc.fifo`. Then
`timeout -s INT 10 ... snapshot` gave rc=124. The traceback stopped at `_run_git` line 205.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_fingerprint_does_not_hang_when_file_becomes_fifo_after_lstat` in `skills/run-agoge/scripts/test_target_snapshot_fingerprint.py`: write `tmp_path/f`; keep `real = os.lstat(f)`; replace `f` with a fifo (`os.unlink`, `os.mkfifo`); `monkeypatch` `os.lstat` so a call with that path returns `real` and every other call goes to the real `os.lstat`; call `target_snapshot._fingerprint(str(tmp_path), "f")` in a daemon thread with the release-and-fail guard from the Test Strategy; the result equals `special:10000` - Acceptance: `pytest -k fingerprint_does_not_hang_when_file_becomes_fifo` fails on the unmodified script.
- [ ] In `_fingerprint`, open with `os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK`, check `os.fstat` as written in the Solution, and read through `os.fdopen` (depends on: previous task) - Acceptance: `pytest -k fingerprint_does_not_hang_when_file_becomes_fifo` passes and `pytest skills/run-agoge/scripts/test_target_snapshot_fingerprint.py` passes.
- [ ] Add `test_git_call_blocked_on_fifo_include_times_out` in `skills/run-agoge/scripts/test_target_snapshot_programs.py`: copy `template_target`; `mkfifo .git/inc.fifo`; `git config include.path inc.fifo`; set `target_snapshot.GIT_TIMEOUT` to 2 with `monkeypatch`; run `snapshot` through `_run` in a daemon thread with the release-and-fail guard; it exits 2 with the one stderr line `target_snapshot: git config timed out after 2 s` (depends on: previous task) - Acceptance: `pytest -k git_call_blocked_on_fifo_include_times_out` fails on the unmodified script.
- [ ] Add `GIT_TIMEOUT = 300`, pass `timeout=GIT_TIMEOUT` in `_run_git`, map `subprocess.TimeoutExpired` to the `Fail` in the Solution, and add the docstring sentence (depends on: previous task) - Acceptance: `pytest -k git_call_blocked_on_fifo_include_times_out` passes.
- [ ] Add the `CHANGELOG.md` entry under `[Unreleased]` `### Fixed` as written in Requirements - Acceptance: `rg -F "turns into a fifo while it is read" CHANGELOG.md` hits.

## Success Criteria

- `pytest -k "fingerprint_does_not_hang_when_file_becomes_fifo or git_call_blocked_on_fifo_include_times_out"` passes; the full suite passes under `dev/bin/release-checks`.
