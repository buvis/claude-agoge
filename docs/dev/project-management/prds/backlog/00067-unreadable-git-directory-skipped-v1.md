---
design: skip
default_model: opus
model_tier_rationale: distinguish checked paths from exclusions without changing symlink handling
---
# A hook planted in an unreadable .git directory passes compare as unchanged

Source: Agoge run 2026-12-23, finding 2 of 17 (MEDIUM, verified, walter), `docs/dev/project-management/audit-results/agoge-2026-12-23.md`.

## Problem

`_gitdir_files` drops directory listing errors. A hook can change in an unlisted directory while compare reports an unchanged target. The threat model includes hooks.

## Solution

Handle listing failures in the existing walk. Raise `Fail` for the common Git directory or any checked subtree. Report the failing path relative to the repo and the OS reason. Preserve GITDIR_UNCHECKED exclusions. Leave traversal cost and worktree coverage unchanged.

## Requirements

### Must have
- An unreadable checked directory must stop both commands with exit 2 and a path-specific error. Excluded subtrees remain excluded.
- Add `- **run-agoge**: snapshot and compare stop when a checked Git directory cannot be listed` under [Unreleased] / Fixed in CHANGELOG.md.

### Nice to have
- None.

## Implementation

### Module: Git directory scan
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`, `CHANGELOG.md`
- **Responsibility**: Surface incomplete coverage of checked Git directories.
- **Exports**: No new public interfaces.
- New symbols: `test_reject_unreadable_git_directory`
- **Risk**: Errors below excluded paths must not block a run. PRD 00057 concerns walk cost and remains held.

### Dependencies
Run through Autopilot on a verified Codex host. Check the controller and task tools first.
Let Autopilot select the lane. Require fresh-session completion review with the full required roster.
Use only Kiro or Copilot for Anthropic reviews. Verify the served model, backend and required effort.
Pause this PRD if a required route is unavailable.

- Git directory scan: No dependencies (foundation).

## Test Strategy

Run the regression cases below in `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`. The original observation follows.

```
**Evidence (confirmed).** `.git/hooks` at mode 111 before and after planting `pre-commit`: `compare` rc 0 `unchanged`, then `git hook run pre-commit` printed `PLANTED-HOOK-RAN`.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_reject_unreadable_git_directory` in `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`. Simulate a permission error listing .git/hooks during snapshot and during compare with a readable baseline. Require exit 2, empty stdout and one stderr line naming .git/hooks and the reason. Use an inert file. Check a readable control and an excluded subtree. No hook should execute. - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py -k reject_unreadable_git_directory` fails on the reported defect before the change. If the premise no longer holds, skip the edit and report the evidence.
- [ ] In `skills/run-agoge/scripts/target_snapshot.py`, handle listing failures in the existing walk. Raise `Fail` for the common Git directory or any checked subtree. Report the failing path relative to the repo and the OS reason. Preserve GITDIR_UNCHECKED exclusions. Leave traversal cost and worktree coverage unchanged. (depends on: the regression test) - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py -k reject_unreadable_git_directory` passes.
- [ ] Add `- **run-agoge**: snapshot and compare stop when a checked Git directory cannot be listed` under [Unreleased] / Fixed in CHANGELOG.md. (depends on: the fix) - Acceptance: `rg -F -- 'snapshot and compare stop when a checked Git directory cannot be listed' CHANGELOG.md` finds the entry.

## Success Criteria

- `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py -k reject_unreadable_git_directory` passes and `dev/bin/release-checks` reports no failures.
