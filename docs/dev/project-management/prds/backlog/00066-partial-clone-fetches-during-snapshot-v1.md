---
design: skip
default_model: opus
model_tier_rationale: security boundary across Git discovery, recursion and error handling
---
# Snapshotting a partial clone runs a program the repo names and writes packs into the target

Source: Agoge run 2026-12-23, finding 1 of 17 (HIGH, verified, trudy), `docs/dev/project-management/audit-results/agoge-2026-12-23.md`.

## Problem

Git can fetch missing objects during a read. That can run target-configured programs and write packs. Both effects violate the snapshot guard threat model.

## Solution

Force GIT_NO_LAZY_FETCH=1 in every Git child environment, including discovery and recursive calls. Use the [Git global option](https://git-scm.com/docs/git) `--no-lazy-fetch` to fail closed on unsupported Git. Keep `--no-optional-locks`. Document the required option and exit 2 when a required object cannot be read. Never retry with fetching enabled.

## Requirements

### Must have
- Snapshot and compare must never fetch missing objects, write packs or retry without protection. A required read failure must stop the run with exit 2.
- Add `- **run-agoge**: snapshot and compare disable lazy fetching and require Git with --no-lazy-fetch support` under [Unreleased] / Fixed in CHANGELOG.md.

### Nice to have
- None.

## Implementation

### Module: Git process settings
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_programs.py`, `CHANGELOG.md`, `skills/run-agoge/SKILL.md`
- **Responsibility**: Enforce the no-fetch policy at the Git process boundary.
- **Exports**: No new public interfaces.
- New symbols: `test_prevent_lazy_fetch`
- **Risk**: Older Git versions may silently ignore the variable. The explicit option makes lack of support visible.

### Dependencies
Run through Autopilot on a verified Codex host. Check the controller and task tools first.
Let Autopilot select the lane. Require fresh-session completion review with the full required roster.
Use only Kiro or Copilot for Anthropic reviews. Verify the served model, backend and required effort.
Pause this PRD if a required route is unavailable.

- Git process settings: No dependencies (foundation).

## Test Strategy

Run the regression cases below in `skills/run-agoge/scripts/test_target_snapshot_programs.py`. The original observation follows.

```
**Evidence (confirmed).** Partial clone with a marker `uploadpack` program and one tree object removed: `snapshot` rc 0, marker `['AGOGE-RAN']`, a new pack in the target. A normal `--filter=tree:0` clone: packs went from 4 to 8.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_prevent_lazy_fetch` in `skills/run-agoge/scripts/test_target_snapshot_programs.py`. Observe subprocess arguments and environments during snapshot and compare on a local fixture, including config discovery and submodule calls. Supply an inherited GIT_NO_LAZY_FETCH=0. Require the forced value and option on every call, plus unchanged target and exit 0. Simulate unsupported Git and a missing required object separately. Require exit 2 without a successful report or fallback. Use inert fixtures only, without network, remote programs or executable payloads. - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_programs.py -k prevent_lazy_fetch` fails on the reported defect before the change. If the premise no longer holds, skip the edit and report the evidence.
- [ ] In `skills/run-agoge/scripts/target_snapshot.py`, force GIT_NO_LAZY_FETCH=1 in every Git child environment, including discovery and recursive calls. Use the [Git global option](https://git-scm.com/docs/git) `--no-lazy-fetch` to fail closed on unsupported Git. Keep `--no-optional-locks`. Document the required option and exit 2 when a required object cannot be read. Never retry with fetching enabled. State the Git option requirement in `skills/run-agoge/SKILL.md`. (depends on: the regression test) - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_programs.py -k prevent_lazy_fetch` passes.
- [ ] Add `- **run-agoge**: snapshot and compare disable lazy fetching and require Git with --no-lazy-fetch support` under [Unreleased] / Fixed in CHANGELOG.md. (depends on: the fix) - Acceptance: `rg -F -- 'snapshot and compare disable lazy fetching and require Git with --no-lazy-fetch support' CHANGELOG.md` finds the entry.

## Success Criteria

- `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_programs.py -k prevent_lazy_fetch` passes and `dev/bin/release-checks` reports no failures.
