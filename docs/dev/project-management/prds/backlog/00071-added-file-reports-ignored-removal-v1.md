---
design: skip
default_model: opus
model_tier_rationale: reconcile grouped paths with plain listings on both sides of the cap
---
# False ignored-removed when a file is only added, and --allow does not clear it

Source: Agoge run 2026-12-23, finding 6 of 17 (MEDIUM, verified, heidi), `docs/dev/project-management/audit-results/agoge-2026-12-23.md`.

## Problem

Adding a normal file can make Git stop grouping ignored children under a directory. Compare reports an ignored removal even with an exact allow entry. This produces a false failure under the documented removal rule.

## Solution

When an ignored directory disappears from the grouped list, check the plain ignored listing for surviving descendants on a whole component boundary. Use that evidence even when the stored after listing exceeds the cap. Suppress only the obsolete directory summary while the directory and ignored children survive. Preserve real file and directory violations. Keep the saved listing bounded.

## Requirements

### Must have
- Adding a normal file alone must leave no violation, even above the cap. A real ignored removal must still fail.
- Add `- **run-agoge**: adding a normal file beside ignored files no longer reports the containing directory as removed` under [Unreleased] / Fixed in CHANGELOG.md.

### Nice to have
- None.

## Implementation

### Module: Ignored directory comparison
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`, `CHANGELOG.md`
- **Responsibility**: Distinguish a changed listing from a removed directory.
- **Exports**: No new public interfaces.
- New symbols: `test_keep_mixed_ignored_directory`
- **Risk**: A mere existence check hides replacement. Repeated Git calls per path could make the check slow.

### Dependencies
Run through Autopilot on a verified Codex host. Check the controller and task tools first.
Let Autopilot select the lane. Require fresh-session completion review with the full required roster.
Use only Kiro or Copilot for Anthropic reviews. Verify the served model, backend and required effort.
Pause this PRD if a required route is unavailable.

- Ignored directory comparison: No dependencies (foundation).

## Test Strategy

Run the regression cases below in `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`. The original observation follows.

```
**Evidence (confirmed).** `logs/` holds only `x.log`; snapshot; add `logs/new.txt`: rc 1, `ignored-removed logs/`. `--allow logs/new.txt` still gives rc 1. Also above the 20000 cap.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_keep_mixed_ignored_directory` in `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`. Start with logs/x.log ignored by extension. Add logs/new.txt and require exit 0 with only that touched path, then no touched paths with --allow logs/new.txt. Repeat below, across and above a reduced cap. With a surviving ignored sibling below the cap, remove x.log and require its ignored-removed violation. Remove the directory or replace it with a file and require the directory violation even with a logs2/ sibling. - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py -k keep_mixed_ignored_directory` fails on the reported defect before the change. If the premise no longer holds, skip the edit and report the evidence.
- [ ] In `skills/run-agoge/scripts/target_snapshot.py`, when an ignored directory disappears from the grouped list, check the plain ignored listing for surviving descendants on a whole component boundary. Use that evidence even when the stored after listing exceeds the cap. Suppress only the obsolete directory summary while the directory and ignored children survive. Preserve real file and directory violations. Keep the saved listing bounded. (depends on: the regression test) - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py -k keep_mixed_ignored_directory` passes.
- [ ] Add `- **run-agoge**: adding a normal file beside ignored files no longer reports the containing directory as removed` under [Unreleased] / Fixed in CHANGELOG.md. (depends on: the fix) - Acceptance: `rg -F -- 'adding a normal file beside ignored files no longer reports the containing directory as removed' CHANGELOG.md` finds the entry.

## Success Criteria

- `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py -k keep_mixed_ignored_directory` passes and `dev/bin/release-checks` reports no failures.
