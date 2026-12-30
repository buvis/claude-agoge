---
design: skip
default_model: opus
model_tier_rationale: scope mode-aware fingerprints to two callers while preserving untracked behavior
---
# chmod +x on an existing git hook is not detected

Source: Agoge run 2026-12-23, finding 10 of 17 (LOW, verified, heidi), `docs/dev/project-management/audit-results/agoge-2026-12-23.md`.

## Problem

Changing an existing hook from inactive to executable leaves its content digest unchanged. The same gap affects a tracked file already listed as dirty. Hooks and tracked files are both in scope.

## Solution

Include the executable bits of regular Git-directory files and dirty tracked files in their compared fingerprints. Use the existing checked file metadata. Keep the non-executable representation and the untracked permission policy from 00030. Preserve symlink, special-file and sampled-file handling.

## Requirements

### Must have
- Report a hook mode change as gitdir and a dirty tracked mode change as tracked. Preserve the untracked mode exception.
- Add `- **run-agoge**: compare detects executable-bit changes to Git hooks and already modified tracked files` under [Unreleased] / Fixed in CHANGELOG.md.

### Nice to have
- None.

## Implementation

### Module: Executable files
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`, `CHANGELOG.md`
- **Responsibility**: Detect executable-bit changes without reading a file twice.
- **Exports**: No new public interfaces.
- New symbols: `test_detect_executable_mode_change`
- **Risk**: Changing all fingerprints would violate the documented untracked exception and current digest assertions.

### Dependencies
Run through Autopilot on a verified Codex host. Check the controller and task tools first.
Let Autopilot select the lane. Require fresh-session completion review with the full required roster.
Use only Kiro or Copilot for Anthropic reviews. Verify the served model, backend and required effort.
Pause this PRD if a required route is unavailable.

- Executable files: No dependencies (foundation).

## Test Strategy

Run the regression cases below in `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`. The original observation follows.

```
**Evidence (confirmed).** Non-executable `pre-commit`, snapshot, `chmod 755`, compare: rc 0. Same for `chmod` on an already-modified tracked file.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_detect_executable_mode_change` in `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`. Use inert text in a non-executable hooks/pre-commit and a modified tracked file. Toggle mode 0644 to 0755 and back with separate baselines. Require exit 1 and gitdir at hooks/pre-commit or tracked at the tracked path. Test each independently. Keep an untracked mode-only change at exit 0. Never invoke the hook. - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py -k detect_executable_mode_change` fails on the reported defect before the change. If the premise no longer holds, skip the edit and report the evidence.
- [ ] In `skills/run-agoge/scripts/target_snapshot.py`, include the executable bits of regular Git-directory files and dirty tracked files in their compared fingerprints. Use the existing checked file metadata. Keep the non-executable representation and the untracked permission policy from 00030. Preserve symlink, special-file and sampled-file handling. (depends on: the regression test) - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py -k detect_executable_mode_change` passes.
- [ ] Add `- **run-agoge**: compare detects executable-bit changes to Git hooks and already modified tracked files` under [Unreleased] / Fixed in CHANGELOG.md. (depends on: the fix) - Acceptance: `rg -F -- 'compare detects executable-bit changes to Git hooks and already modified tracked files' CHANGELOG.md` finds the entry.

## Success Criteria

- `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py -k detect_executable_mode_change` passes and `dev/bin/release-checks` reports no failures.
