---
design: skip
default_model: opus
model_tier_rationale: define canonical serialization and preserve shape diagnostics and recursive comparisons
---
# A snapshot file with an emptied list or map passes compare as unchanged while real changes are hidden

Source: Agoge run 2026-12-23, finding 5 of 17 (MEDIUM, verified, trudy, wendy), `docs/dev/project-management/audit-results/agoge-2026-12-23.md`.

## Problem

`_check_shape` accepts an empty collection of the right type. Clearing a recorded collection can hide a deletion. The threat model rules out an unchanged verdict on damaged input.

## Solution

Include a required top-level SHA-256 digest in the unreleased version 5 snapshot returned by `take_snapshot`. Cover the entire body except its own digest using sorted compact ASCII JSON, including nested data. In `_load`, keep shape and repository diagnostics first. Reject an absent, malformed or mismatched digest with exit 2 before comparison. Document that a checksum detects edits with a stale digest and gives no protection against deliberate recomputation.

## Requirements

### Must have
- Reject a changed body with a stale digest before reporting any result. Accept equivalent JSON formatting and preserve specific errors for invalid fields.
- Add `- **run-agoge**: compare rejects a missing or stale snapshot checksum before reporting the target unchanged` under [Unreleased] / Fixed in CHANGELOG.md.

### Nice to have
- None.

## Implementation

### Module: Snapshot integrity
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_compare.py`, `CHANGELOG.md`
- **Responsibility**: Bind all recorded fields to the baseline written for the current run.
- **Exports**: No new public interfaces.
- New symbols: `test_reject_edited_snapshot_body`
- **Risk**: Hashing raw file bytes would reject a harmless JSON rewrite. Older development snapshots without the digest need a new baseline.

### Dependencies
Run through Autopilot on a verified Codex host. Check the controller and task tools first.
Let Autopilot select the lane. Require fresh-session completion review with the full required roster.
Use only Kiro or Copilot for Anthropic reviews. Verify the served model, backend and required effort.
Pause this PRD if a required route is unavailable.

- Snapshot integrity: No dependencies (foundation).

## Test Strategy

Run the regression cases below in `skills/run-agoge/scripts/test_target_snapshot_compare.py`. The original observation follows.

```
**Evidence (confirmed).** Ignored file deleted: rc 1. Same compare with `"ignored": []` in the file: rc 0 `unchanged`. Same for `untracked` and `worktree_heads`.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_reject_edited_snapshot_body` in `skills/run-agoge/scripts/test_target_snapshot_compare.py`. Start with valid nonempty ignored, untracked and worktree_heads fields. Empty each independently with the original digest intact. Include a changed nested value of valid type and a removed or replaced digest. Each compare must exit 2 with no stdout and one diagnostic. Reordering keys and changing whitespace must pass. Check a real deletion against the intact baseline still exits 1. Keep field-specific errors and direct serialization of take_snapshot working. - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_compare.py -k reject_edited_snapshot_body` fails on the reported defect before the change. If the premise no longer holds, skip the edit and report the evidence.
- [ ] In `skills/run-agoge/scripts/target_snapshot.py`, include a required top-level SHA-256 digest in the unreleased version 5 snapshot returned by `take_snapshot`. Cover the entire body except its own digest using sorted compact ASCII JSON, including nested data. In `_load`, keep shape and repository diagnostics first. Reject an absent, malformed or mismatched digest with exit 2 before comparison. Document that a checksum detects edits with a stale digest and gives no protection against deliberate recomputation. (depends on: the regression test) - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_compare.py -k reject_edited_snapshot_body` passes.
- [ ] Add `- **run-agoge**: compare rejects a missing or stale snapshot checksum before reporting the target unchanged` under [Unreleased] / Fixed in CHANGELOG.md. (depends on: the fix) - Acceptance: `rg -F -- 'compare rejects a missing or stale snapshot checksum before reporting the target unchanged' CHANGELOG.md` finds the entry.

## Success Criteria

- `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_compare.py -k reject_edited_snapshot_body` passes and `dev/bin/release-checks` reports no failures.
