# Backlog review - claude-agoge - 2026-12-13

Verdict: GO (0 Blocking open after the apply pass)

13 PRDs, 00048-00065, emitted by the agoge walks of 2026-12-10 and 2026-12-11. `wip/` is empty. `hold/` has 7 PRDs (00041, 00045, 00054, 00057, 00058, 00061, 00063). There is no `discovery/` directory. Sequence numbers are unique across `prds/` and `intake/`. Only PRD files are in `backlog/`.

This GO has limits. No test ran in this review. Three claims are not verified; see "Not done".

## Map

| # | PRD | template | lines (pre-edit) | subsystem | depends on | lane | verdict |
|---|---|---|---|---|---|---|---|
| 00048 | non-utf8-filter-driver-still-runs | minimal | 65 | target_snapshot `_own_filter_overrides` | before 00051 | fast-track | READY |
| 00049 | malformed-nested-snapshot-passes-compare | minimal | 91 | target_snapshot `_load` | - | fast-track | FIX -> READY |
| 00050 | ignored-deletion-hidden-by-overflow | minimal | 77 | target_snapshot `_ignored_violations` | - | fast-track | FIX -> READY |
| 00051 | unreadable-untracked-directory-skipped | minimal | 71 | target_snapshot `_base_env`, `_snapshot_untracked` | 00048 | fast-track | FIX -> READY |
| 00052 | snapshot-hangs-on-fifo-race | minimal | 69 | target_snapshot `_fingerprint`, `_run_git` | - | fast-track | FIX -> READY |
| 00053 | linked-worktree-state-unchecked | minimal | 70 | target_snapshot `_snapshot_worktrees`, `_gitdir_files` | - | fast-track | FIX -> READY |
| 00055 | gitdir-error-names-wrong-path | minimal | 61 | target_snapshot `_gitdir_files` | - | fast-track | FIX -> READY |
| 00056 | snapshot-format-break-unlabelled | minimal | 53 | CHANGELOG | - | solo | READY |
| 00059 | splitindex-sharedindex-false-violation | minimal | 60 | target_snapshot `_gitdir_files` | - | fast-track | FIX -> READY |
| 00060 | close-snapshot-test-speed-prd | minimal | 56 | PRD housekeeping (hold -> done) | - | solo | FIX -> READY |
| 00062 | allocator-error-messages-unclear | minimal | 74 | allocator `main`, `claim` | was: held 00058 | fast-track | FIX -> READY |
| 00064 | git-error-names-wrong-command | minimal | 61 | target_snapshot `_run_git` | 00052 (soft) | fast-track | FIX -> READY |
| 00065 | allow-path-forms-silently-ignored | minimal | 60 | target_snapshot `run` | - | fast-track | FIX -> READY |

Lanes come from `autopilot` 0.10.0 `run-autopilot/cli/lane.py`, run over each file. `fast-track/scripts/cards_from_prd.py` renders one card for each of the 11 fast-track PRDs, before and after the edits.

## Findings

### Blocking (all resolved by edits)

- [00062] D grounding: the PRD had a hard dependency on PRD 00058, which went to `hold/` on 2026-12-11. Its steps 2 and 3 changed "the directory-fd walk that PRD 00058 added", and the third task's acceptance read "fails on the script as it stands after PRD 00058". That walk is not in the code. Today a regular-file or dangling-symlink `backlog` fails in `backlog.mkdir` (`allocate_prd_number.py:114`) and never reaches the changed branch. -> fails as: stall (the tests for finding 11 cannot go green; `stopped: gate 2`). Fix: the mechanism is restated on the current code. The messages and the cases did not change.
- [00062] E cross-invalidation: the new symlink message breaks `test_claim_rejects_backlog_symlink_at_claim_time` (`test_allocate_prd_number.py:378` asserts `resolves outside`). The PRD checked only `test_cli_refuses_backlog_symlink_leaving_repo`. No task changed the broken assertion. -> fails as: stall (`stopped: gate 3`, the file suite is red). Fix: the test task changes that assertion, with an `rg` premise.
- [00062] B contract: the PRD picked the message by errno (`ELOOP` gives "is a symlink", `ENOTDIR` gives "is not a directory"). The code today treats both errnos as one case. My claim, not verified here: Linux can report `ENOTDIR` for a symlink opened with `O_DIRECTORY | O_NOFOLLOW`. If so, the symlink test passes on macOS (where the lane runs) and fails on the ubuntu CI job. -> fails as: wrong-TDD lock-in. Fix: one rule by `os.path.islink(backlog)`. It is correct for either errno.
- [00049, 00050, 00051, 00052, 00053, 00055, 00064, 00065; 00059 for its CHANGELOG line] B contract, systemic: task lines pointed at "the Solution", "Requirements" or "the Test Strategy". A fast-track card holds only the `## Problem` section and the task lines (`cards_from_prd.py` `_render`, `lane.py` `plan_cards`). The test author reads the card and nothing else. The implementor reads only the tests. The worst cases: 00049 task 1 (13 mutations in a table the test author never sees), 00064 task 1 ("the two inputs from Requirements"), 00052 tasks 1 and 3 ("the release-and-fail guard from the Test Strategy"). -> fails as: wrong-TDD lock-in for the test lines, rework thrash for the others (reviewers judge the diff against a card that names text it does not hold). Fix: each task line now has its exact contract.
- [00052] B unattended hang: the guard said "opens the fifo's write end ... joins, and fails". Read as written, that join has no timeout while the write end stays open, so the reader blocks in `read()`. The first gate of this card runs red by design, so the red check itself would hang. For the git test, a release of the first git call leaves the next git call of the same snapshot blocked on the same fifo. -> fails as: unattended hang. Fix: every join has a timeout; the test closes the write end after 1 s; the git test unlinks the fifo before it closes the write end. This is reasoning from fifo semantics. It was not run.
- [00059] B contract: the must-have "a `sharedindex.x` file in a subdirectory is still fingerprinted" had no test. The implementor sees only the tests, and a rule on the base name passes them. -> fails as: wrong-TDD lock-in (a weaker check ships green). Fix: the test writes `.git/info/sharedindex.x` and expects a `gitdir` violation.

### Non-blocking (applied)

- [00050, 00051, 00052, 00053] Each new docstring sentence was pinned only by an `rg` acceptance. The lane does not run `rg` as a gate, and the implementor does not see the task lines. A missed docstring edit is the class of defect that wendy reports (00050 and 00051 exist for that reason). Applied: one test in each PRD asserts a phrase of the new sentence in `target_snapshot.__doc__`.
- [00052] The test asserts `GIT_TIMEOUT == 300` before it patches the value. The old text pinned only that the name exists.
- [00049] `untracked = ["scratch.txt", 1]` must read `is malformed: untracked`, but the existing `untracked_fingerprints` membership check would answer first. Applied: the order is stated in the Solution and in the task.
- [00051] The test now checks `compare` also (the must-have names both commands) and skips for root. [00055] The root skip and the `finally` are now in the task line.
- [00064] A `("-z",)` case pins the `args[0]` fallback.
- [00050] The `New symbols:` line held a "(rename of ...)" note that hid its third symbol from `ground_prd.py`; the note is now in Risk only. "20001-file" is reworded, so `check_links.py` no longer reads it as a PRD number. The task that renames an existing test has an `rg -c` premise.
- [00059] The Dependencies line named the held PRDs 00054 and 00057. It now names 00053 and 00055, which edit the same function.
- [00060] `model_tier_rationale` added (create-prd 5.6 asks for it when `default_model` is omitted). The first task has a premise on the two hold files.

### Non-blocking (not applied, recorded)

- [00048 with 00051] 00051 sets `LC_ALL=C` for each git call. Under `C` the old regex discovery also matches a key with invalid UTF-8. After 00051 lands, the 00048 test cannot fail if the Python-side matching is reverted. Both fixes stay (two layers). I found no small fix for the test.
- [00053] The PRD fingerprints the raw bytes of `worktrees/<name>/index`. A plain `git status` by another process in that linked worktree, after an mtime change, rewrites that index. Compare then reports a `gitdir` violation with no content change. That is the class of false alarm that 00059 removes for `sharedindex.*`. The operator chose this option on 2026-12-10. The PRD's Risk line covers only the script's own git calls. Left as decided.
- [00052 against the threat model] The lstat-to-open swap is a race between a check and its use. `meta/snapshot-threat-model.md` lists that class as out of scope, and the same file lists 00052 as kept. I kept 00052 whole: the triage names it, and a hang stops the whole run.
- [00048, 00065] The docstring of `_own_filter_overrides` and the `--help` and docstring wording of `--allow` are not pinned by a test. Residual risk: one rework round.
- [00056, 00060] Two very small PRDs. Each takes one solo session. Not merged; see Reshapes.

### Rejected (false positives, with evidence)

- `ground_prd.py`: 17 `unresolved` rows remain. None is a repo symbol, and the resolver searches only the repo. Python: `FileNotFoundError`, `FileExistsError`, `RecursionError`, `lexists`, `os.path.isabs`. Environment variables: `LANG`, `LC_ALL`, `PATH`. Names local to a fixture: `nogit`, `sub1`, `sharedindex.x`. One module-qualified form of a declared-new symbol: `target_snapshot._git_subcommand`. No autopilot step runs this script, so the rows cannot stop the loop.
- `check_links.py`: the `git mv` task of 00060 (line 53) cites two files under `prds/done/`. Its own `git mv` task creates them, so they are forward references.
- [00049] The rule "`ignored_overflow` is greater than `IGNORED_FILE_CAP`" was checked against `test_v4_snapshot_refused_after_ignored_cap` (cap patched to 3, overflow 4). It holds, because the cap is read at call time.
- [00050] The new rule was checked by reading against `test_ignored_listing_over_cap_records_directories_only` and `test_crossing_cap_keeps_nested_repo_dir_named_by_plain_listing`. Both still hold. The changed assertion of the renamed test is correct in sorted order.
- [00055] `test_unreadable_git_dir_file_names_the_file` asserts only the file name, so the new path keeps it green.
- [00051] `test_fingerprint_of_very_deep_path_is_absent` calls `_fingerprint` with a path that is not on disk. No snapshot runs, so the new fail-closed rule does not touch it.
- [00052] The expected line `git config timed out after 2 s` is correct: the first git call of a snapshot is the filter discovery in `_own_filter_overrides`.
- [00065] `skills/run-agoge/SKILL.md` passes only clean relative paths to `--allow` (lines 155-156). No existing test passes an absolute path, `.` or `..`.

### Questions

- None open. The assumptions that the operator can change are under "Decisions applied".

## Reshapes

None applied. Two were prepared.

**00062, which depended on a held PRD.** Three options.

1. **Recommended, applied: restate it on the current code.** Good: it keeps the triage of 2026-12-11 (00062 kept, 00058 held) and all four findings. Bad: the review wrote a mechanism that the emitter did not. Ugly: if 00058 returns, its rewrite of `claim()` must keep these messages; the PRD's Risk line says so.
2. Hold 00062 with 00058. Good: one `mv`, no new text. Bad: findings 8, 12 and 13 need nothing from 00058 and would wait for a PRD that may never run. Ugly: the 0.3.1 CHANGELOG claim "reports errors as one line with exit 2" stays false.
3. Split it: keep findings 8, 12 and 13, and move finding 11 to hold. Good: no new mechanism. Bad: a new number and a second PRD for a three-line change. Ugly: the cluster the operator approved as one is broken up.

**00052, which mixes a race and a timeout.** Three options.

1. **Recommended, applied: keep it whole.** Good: the triage names 00052 as kept. Bad: its first half is a check-to-use race, which the threat model calls out of scope. Ugly: the threat model and its own triage list disagree until someone adds a sentence.
2. Split it: keep the git timeout, hold the fifo swap. Good: it follows the threat model to the letter. Bad: a new number, and the hang stays possible. Ugly: finding 5 was raised in two runs and would come back in the next one.
3. Hold all of it. Good: nothing. Bad: a target whose config include is a fifo still hangs the run for ever, and that needs no race.

Considered and not prepared further: merge 00056 into 00050 (both edit the same CHANGELOG entry, in different words; either order works). The 2026-11-17 review kept such pairs apart, and a solo docs session is cheap.

## Gaps

- **Emitter drift, fourth time.** `skills/run-agoge/references/prd-emission.md` still emits task lines that point at other sections. Its template task lines carry no contract (lines 107-108), while line 122 warns that "the test author sees only the task line". Follow-up 1 of `backlog-review-2026-11-17.md` is still open. The next agoge walk will emit the same shapes.
- **00058 and 00062.** If the held 00058 returns to the backlog, check it against the messages that 00062 lands.
- **No release work.** After this batch `[Unreleased]` holds about 30 entries. The release is manual (`dev/bin/release`), and no PRD owns it.
- **Threat model.** It does not say whether a race that hangs the check is in scope (see 00052).
- Each fix-type PRD has a regression test. There is no producer or consumer hole. No PRD depends on a higher number.

## End state after this batch

Filter discovery works on bytes, and every git call runs under `LC_ALL=C` with a 300-second timeout. A snapshot fails closed on an untracked directory that git cannot open. A file that turns into a fifo between `lstat` and `open` no longer blocks. Compare rejects a snapshot with a malformed nested field, reports an ignored file deleted while the run crosses the 20000 cap, and checks a linked worktree's config, lock, index and refs, and the main worktree's HEAD from a linked target. A split-index repo no longer fails on `sharedindex.*`. Errors name the real git command, the real path under `.git`, and the real cause in the allocator. `--allow` accepts `./` and rejects absolute and `..` paths. PRDs 00041 and 00045 close with measured evidence. Still open: five held PRDs (00054, 00057, 00058, 00061, 00063), the emitter, the release, and the two accepted weak points above (the 00048 test after 00051, the raw index fingerprint in 00053).

## Frontmatter tuning

| PRD | set | why |
|---|---|---|
| 00060 | `model_tier_rationale` added | create-prd 5.6: write it when `default_model` is omitted |
| all others | unchanged | fields and values are valid; the classifier gives the wanted lane without `lane:` |

## Decisions applied

The agent adjudicated every item under the standing authorization. All changes are reversible text edits to 11 backlog PRDs (00048 and 00056 are unchanged). There was no merge, split, renumber or hold, and no interactive walk.

Assumptions the operator can change:

1. 00062 is restated on the current code and not held. The message is chosen by `os.path.islink`, not by errno.
2. 00052 stays whole, with its race half.
3. 00053 keeps the raw fingerprint of a linked worktree's index.
4. 00050 to 00053: a test asserts a phrase of each new docstring sentence.
5. 00059: the test has a negative case for a `sharedindex.x` file in a subdirectory.
6. 00052: the two test guards (1 s wait, close, second join; unlink for the git test).
7. 00051: the first test checks `compare` also.

After the apply pass:

- Lens A passes on all 13: each `minimal.md` heading is present in order (plus the emitter's `## Test Strategy`), every task line has `Acceptance:` (46 of 46), the frontmatter holds only recognized fields with valid values, and no stub marker is left.
- `cards_from_prd.py` renders one card for each of the 11 fast-track PRDs. Each first gate is red on the unmodified code by construction. No gate is a bare or chained command. Each card has a `changelog:` task with the entry text in it.
- `ground_prd.py`: only the 17 false positives above remain (exit 1). `check_links.py`: only the two forward references of 00060 remain in backlog.

## Not done

- No test ran. Each "red before" and "green after" claim comes from reading the code and the tests.
- The Linux errno for a symlink opened with `O_DIRECTORY | O_NOFOLLOW` is not verified. The 00062 fix does not depend on it.
- No PRD claim about git behaviour was run again: the `could not open directory` warning (and its `File name too long` form on Linux), the block on a fifo include, the unchanged index bytes after a same-tree `checkout --detach` in a linked worktree (00053; the PRD says git 2.56.1), the `sharedindex.*` write, the symlinked-gitlink error. Each has a quoted reproduction from the runs.
- `en_US.UTF-8` on the ubuntu CI image (00048) is not verified. The PRD says so.
- The `autopilot:plan-tasks` budget rules (steps 4-4.7) were not consulted. No PRD takes the full lane, and the largest is under 100 lines.
- Lens D ran inline, not through one subagent per PRD: all 13 PRDs touch two scripts, and both were read in full.

## Follow-up

1. Fix `skills/run-agoge/references/prd-emission.md`: contract in the task lines, a guard for each test that can hang, a test for each must-have, the CHANGELOG entry text in its task. Proposed: one PRD through `/create-prd`. This is the fourth review that repairs the same shapes.
2. Add one sentence to `meta/snapshot-threat-model.md`: is a race that hangs the check in scope? Proposed: yes, because a hang stops the run.
3. Watch the first ubuntu CI run after 00048, 00051 and 00062 land. Their tests depend on the locale, on git's message text and on platform errno.
4. If 00058 returns to the backlog, review it against 00062.
