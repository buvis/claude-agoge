---
design: skip
default_model: opus
model_tier_rationale: distinguish lifecycle links from the supported parent and preserve backlog checks
---
# The allocator can reuse numbers when a lifecycle directory is a symlink

Source: Agoge run 2026-12-23, finding 14 of 17 (LOW, verified, walter), `docs/dev/project-management/audit-results/agoge-2026-12-23.md`.

## Problem

A static symlink at a lifecycle directory can hide all its reserved numbers from `claimed_numbers`. This contradicts the documented no-reuse rule. It needs no concurrent rename.

## Solution

Reject a symlink at a lifecycle directory directly under prds/ before any claim, including a dangling link. Report the full path and `is a symlink` and exit 2. Keep the current backlog refusal and the supported in-repo link at the prds root. Never follow the archive link.

## Requirements

### Must have
- Stop before allocation with exit 2 and identify the lifecycle link. Keep supported links at the parent prds/ root.
- Add `- **run-agoge**: PRD allocation refuses symlinked lifecycle directories that can hide reserved numbers` under [Unreleased] / Fixed in CHANGELOG.md.

### Nice to have
- None.

## Implementation

### Module: Lifecycle directory links
- **Location**: `skills/run-agoge/scripts/allocate_prd_number.py`, `skills/run-agoge/scripts/test_allocate_prd_number.py`, `CHANGELOG.md`
- **Responsibility**: Reject linked lifecycle directories while preserving supported parent links.
- **Exports**: No new public interfaces.
- New symbols: `test_reject_symlinked_prd_archive`
- **Risk**: Rejecting the parent prds/ link too would break an explicitly supported layout. The held swap races are unrelated.

### Dependencies
Run through Autopilot on a verified Codex host. Check the controller and task tools first.
Let Autopilot select the lane. Require fresh-session completion review with the full required roster.
Use only Kiro or Copilot for Anthropic reviews. Verify the served model, backend and required effort.
Pause this PRD if a required route is unavailable.

- Lifecycle directory links: No dependencies (foundation).

## Test Strategy

Run the regression cases below in `skills/run-agoge/scripts/test_allocate_prd_number.py`. The original observation follows.

```
**Evidence (confirmed on 3.15; other versions mocked).** `prds/done` linked to `archive/` holding `00007-old-v1.md`: rc 0, claimed `00001`.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_reject_symlinked_prd_archive` in `skills/run-agoge/scripts/test_allocate_prd_number.py`. Link done/ to an archive containing 00001 and 00007. Require exit 2, no stdout, a single diagnostic naming the link and no created PRD. Repeat with a dangling link and a linked hold/. A normal directory must allow 00008. Preserve test_cli_follows_symlink_inside_repo. - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_allocate_prd_number.py -k reject_symlinked_prd_archive` fails on the reported defect before the change. If the premise no longer holds, skip the edit and report the evidence.
- [ ] In `skills/run-agoge/scripts/allocate_prd_number.py`, reject a symlink at a lifecycle directory directly under prds/ before any claim, including a dangling link. Report the full path and `is a symlink` and exit 2. Keep the current backlog refusal and the supported in-repo link at the prds root. Never follow the archive link. (depends on: the regression test) - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_allocate_prd_number.py -k reject_symlinked_prd_archive` passes.
- [ ] Add `- **run-agoge**: PRD allocation refuses symlinked lifecycle directories that can hide reserved numbers` under [Unreleased] / Fixed in CHANGELOG.md. (depends on: the fix) - Acceptance: `rg -F -- 'PRD allocation refuses symlinked lifecycle directories that can hide reserved numbers' CHANGELOG.md` finds the entry.

## Success Criteria

- `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_allocate_prd_number.py -k reject_symlinked_prd_archive` passes and `dev/bin/release-checks` reports no failures.
