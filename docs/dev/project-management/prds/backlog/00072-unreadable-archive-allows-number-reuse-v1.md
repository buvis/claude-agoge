---
design: skip
default_model: opus
model_tier_rationale: preserve scan coverage, optional roots and locking across Python versions
---
# The allocator can reuse a PRD number when a lifecycle directory is unreadable

Source: Agoge run 2026-12-23, finding 7 of 17 (MEDIUM, verified, walter, wendy), `docs/dev/project-management/audit-results/agoge-2026-12-23.md`.

## Problem

`claimed_numbers` silently misses an unreadable lifecycle directory. This breaks the promise that completed and parked numbers stay reserved. The observed 00001 after 00007 proves an incomplete scan. An existing 00001 makes the duplicate observable.

## Solution

Use a scan that propagates directory listing errors to the existing one-line CLI error handler. Abort before exclusive creation. Name the directory and OS reason. Preserve locking, absent optional roots and nested Markdown files. Do not follow directory links during traversal.

## Requirements

### Must have
- Any unreadable directory in the scan must stop allocation with exit 2 and no claim. A missing optional root must still work.
- Add `- **run-agoge**: PRD allocation stops and names a directory it cannot scan before claiming a number` under [Unreleased] / Fixed in CHANGELOG.md.

### Nice to have
- None.

## Implementation

### Module: PRD number scan
- **Location**: `skills/run-agoge/scripts/allocate_prd_number.py`, `skills/run-agoge/scripts/test_allocate_prd_number.py`, `CHANGELOG.md`
- **Responsibility**: Refuse to allocate from an incomplete list of existing numbers.
- **Exports**: No new public interfaces.
- New symbols: `test_reject_unreadable_prd_archive`
- **Risk**: Globbing can suppress permission errors. This fixed directory is independent of the rename races in 00058 and 00061.

### Dependencies
Run through Autopilot on a verified Codex host. Check the controller and task tools first.
Let Autopilot select the lane. Require fresh-session completion review with the full required roster.
Use only Kiro or Copilot for Anthropic reviews. Verify the served model, backend and required effort.
Pause this PRD if a required route is unavailable.

- PRD number scan: No dependencies (foundation).

## Test Strategy

Run the regression cases below in `skills/run-agoge/scripts/test_allocate_prd_number.py`. The original observation follows.

```
**Evidence (confirmed, mode 000 stands in for another owner).** `prds/done/00007-old-v1.md` present, `done` at mode 000: rc 0, claimed `00001-...`, stderr empty.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_reject_unreadable_prd_archive` in `skills/run-agoge/scripts/test_allocate_prd_number.py`. Place 00001 and 00007 in done/ with an empty backlog. Deny listing done/ using a deterministic permission failure. Require exit 2, empty stdout, one diagnostic naming done/ and no claim. Restore access and require 00008. Exercise a nested listing failure too. Preserve missing optional roots and concurrent claims. - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_allocate_prd_number.py -k reject_unreadable_prd_archive` fails on the reported defect before the change. If the premise no longer holds, skip the edit and report the evidence.
- [ ] In `skills/run-agoge/scripts/allocate_prd_number.py`, use a scan that propagates directory listing errors to the existing one-line CLI error handler. Abort before exclusive creation. Name the directory and OS reason. Preserve locking, absent optional roots and nested Markdown files. Do not follow directory links during traversal. (depends on: the regression test) - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_allocate_prd_number.py -k reject_unreadable_prd_archive` passes.
- [ ] Add `- **run-agoge**: PRD allocation stops and names a directory it cannot scan before claiming a number` under [Unreleased] / Fixed in CHANGELOG.md. (depends on: the fix) - Acceptance: `rg -F -- 'PRD allocation stops and names a directory it cannot scan before claiming a number' CHANGELOG.md` finds the entry.

## Success Criteria

- `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_allocate_prd_number.py -k reject_unreadable_prd_archive` passes and `dev/bin/release-checks` reports no failures.
