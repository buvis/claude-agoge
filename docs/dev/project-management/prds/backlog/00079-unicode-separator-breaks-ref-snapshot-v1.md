---
design: skip
default_model: sonnet
model_tier_rationale: split on LF only and skip empty records, checked by exact ref round trips
---
# A branch name containing U+2028 makes the repo impossible to snapshot

Source: Agoge run 2026-12-23, finding 16 of 17 (LOW, verified, heidi), `docs/dev/project-management/audit-results/agoge-2026-12-23.md`.

## Problem

Splitting decoded Git records on all Unicode line breaks makes a valid ref impossible to snapshot. The documented ref check then blocks the whole run.

## Solution

Parse `_snapshot_refs` records only at LF boundaries using `.split("\n")` and skip empty records. Keep the NUL field separator and filesystem decoding. Leave byte-oriented worktree parsing and diagnostic formatting alone.

## Requirements

### Must have
- Preserve U+2028 inside a ref across snapshot and compare. Keep empty listings and non-UTF-8 names valid.
- Add `- **run-agoge**: snapshot preserves Unicode line separators inside Git ref names` under [Unreleased] / Fixed in CHANGELOG.md.

### Nice to have
- None.

## Implementation

### Module: Git ref parsing
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_fingerprint.py`, `CHANGELOG.md`
- **Responsibility**: Parse Git record delimiters without splitting valid names.
- **Exports**: No new public interfaces.
- New symbols: `test_preserve_unicode_ref_separator`
- **Risk**: A naive LF split yields an empty record for empty output. Keep that case valid.

### Dependencies
Run through Autopilot on a verified Codex host. Check the controller and task tools first.
Let Autopilot select the lane. Require fresh-session completion review with the full required roster.
Use only Kiro or Copilot for Anthropic reviews. Verify the served model, backend and required effort.
Pause this PRD if a required route is unavailable.

- Git ref parsing: No dependencies (foundation).

## Test Strategy

Run the regression cases below in `skills/run-agoge/scripts/test_target_snapshot_fingerprint.py`. The original observation follows.

```
**Evidence (confirmed).** Branch `x<U+2028>y`: `snapshot` rc 2, `unexpected ValueError`.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_preserve_unicode_ref_separator` in `skills/run-agoge/scripts/test_target_snapshot_fingerprint.py`. Create a local branch with U+2028 between x and y. Require snapshot success, one exact branch key with that character and the correct object ID, then exit 0 on unchanged compare. Delete the branch and require exit 1 with a ref violation preserving its full name. Cover an empty ref listing and retain the non-UTF-8 tests. - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_fingerprint.py -k preserve_unicode_ref_separator` fails on the reported defect before the change. If the premise no longer holds, skip the edit and report the evidence.
- [ ] In `skills/run-agoge/scripts/target_snapshot.py`, parse `_snapshot_refs` records only at LF boundaries using `.split("\n")` and skip empty records. Keep the NUL field separator and filesystem decoding. Leave byte-oriented worktree parsing and diagnostic formatting alone. (depends on: the regression test) - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_fingerprint.py -k preserve_unicode_ref_separator` passes.
- [ ] Add `- **run-agoge**: snapshot preserves Unicode line separators inside Git ref names` under [Unreleased] / Fixed in CHANGELOG.md. (depends on: the fix) - Acceptance: `rg -F -- 'snapshot preserves Unicode line separators inside Git ref names' CHANGELOG.md` finds the entry.

## Success Criteria

- `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_fingerprint.py -k preserve_unicode_ref_separator` passes and `dev/bin/release-checks` reports no failures.
