---
design: skip
default_model: opus
model_tier_rationale: combine status, index flags and file fingerprints without losing independent violations
---
# Edits and deletes of assume-unchanged or skip-worktree files read as unchanged

Source: Agoge run 2026-12-23, finding 4 of 17 (MEDIUM, verified, heidi), `docs/dev/project-management/audit-results/agoge-2026-12-23.md`.

## Problem

Git status can omit changes to tracked paths marked assume-unchanged or skip-worktree. The stage listing also omits those flags. The threat model requires checking tracked files and the index.

## Solution

Read `git ls-files -v -z` through the guarded Git helper. Keep the flagged paths and flag state in the index comparison. Fingerprint flagged files, including absent files, in the tracked comparison without losing existing dirty state. Decode paths as filesystem bytes. Keep index changes independent of --allow.

## Requirements

### Must have
- Detect tracked edits and deletions under either flag. Report a flag change as an index violation even for an allowed path.
- Add `- **run-agoge**: compare detects changes to tracked files marked assume-unchanged or skip-worktree and reports changes to those flags` under [Unreleased] / Fixed in CHANGELOG.md.

### Nice to have
- None.

## Implementation

### Module: Index flags
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_repo_state.py`, `CHANGELOG.md`
- **Responsibility**: Compare flagged files and index state without modifying the checkout.
- **Exports**: No new public interfaces.
- New symbols: `test_detect_flagged_tracked_writes`
- **Risk**: Sparse checkouts have many absent paths. Stable absence must compare equal. Do not edit the index to reveal changes.

### Dependencies
Run through Autopilot on a verified Codex host. Check the controller and task tools first.
Let Autopilot select the lane. Require fresh-session completion review with the full required roster.
Use only Kiro or Copilot for Anthropic reviews. Verify the served model, backend and required effort.
Pause this PRD if a required route is unavailable.

- Index flags: No dependencies (foundation).

## Test Strategy

Run the regression cases below in `skills/run-agoge/scripts/test_target_snapshot_repo_state.py`. The original observation follows.

```
**Evidence (confirmed).** `git update-index --skip-worktree a.txt`, snapshot, delete `a.txt`, compare: rc 0, `violations=[]`. Setting the flag after the snapshot hides the change too.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_detect_flagged_tracked_writes` in `skills/run-agoge/scripts/test_target_snapshot_repo_state.py`. Parameterize both flags, including both together. With a flag already set, change and delete a tracked file in separate cases. Require exit 1 and a tracked violation naming that file. Check an absent skipped path stays unchanged until created. Set or clear a flag after snapshot and require an index violation, even with --allow. Cover a path with spaces and an unchanged control. - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_repo_state.py -k detect_flagged_tracked_writes` fails on the reported defect before the change. If the premise no longer holds, skip the edit and report the evidence.
- [ ] In `skills/run-agoge/scripts/target_snapshot.py`, read `git ls-files -v -z` through the guarded Git helper. Keep the flagged paths and flag state in the index comparison. Fingerprint flagged files, including absent files, in the tracked comparison without losing existing dirty state. Decode paths as filesystem bytes. Keep index changes independent of --allow. (depends on: the regression test) - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_repo_state.py -k detect_flagged_tracked_writes` passes.
- [ ] Add `- **run-agoge**: compare detects changes to tracked files marked assume-unchanged or skip-worktree and reports changes to those flags` under [Unreleased] / Fixed in CHANGELOG.md. (depends on: the fix) - Acceptance: `rg -F -- 'compare detects changes to tracked files marked assume-unchanged or skip-worktree and reports changes to those flags' CHANGELOG.md` finds the entry.

## Success Criteria

- `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_repo_state.py -k detect_flagged_tracked_writes` passes and `dev/bin/release-checks` reports no failures.
