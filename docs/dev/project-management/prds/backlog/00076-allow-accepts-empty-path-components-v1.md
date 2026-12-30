---
design: skip
default_model: opus
model_tier_rationale: coordinate path normalization, help and exact error behavior
---
# compare --allow accepts a//b, a/./b and dir/. but exempts nothing

Source: Agoge run 2026-12-23, finding 12 of 17 (LOW, verified, walter, heidi, wendy), `docs/dev/project-management/audit-results/agoge-2026-12-23.md`.

## Problem

`_normalize_allow` promises to reject embedded dot components. Empty interior and dot components pass and exempt nothing, causing a false failure.

## Solution

After stripping leading ./ components, reject a dot or empty interior component and a final dot. Permit one trailing slash for directories. Preserve rejection of absolute, empty and parent paths. Exit 2 with a single diagnostic quoting the original entry for newly rejected forms. Align the helper docstring, module description and compare help with the rule.

## Requirements

### Must have
- Reject embedded dot or empty components with exit 2. Preserve leading ./ and one trailing directory slash.
- Add `- **run-agoge**: compare rejects empty and dot components inside --allow paths instead of silently ignoring them` under [Unreleased] / Fixed in CHANGELOG.md.

### Nice to have
- None.

## Implementation

### Module: Allow path validation
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_compare.py`, `CHANGELOG.md`
- **Responsibility**: Validate path components before applying exemptions.
- **Exports**: No new public interfaces.
- New symbols: `test_reject_invalid_allow_components`
- **Risk**: Collapsing repeated separators too early can turn an invalid absolute path into an exemption.

### Dependencies
Run through Autopilot on a verified Codex host. Check the controller and task tools first.
Let Autopilot select the lane. Require fresh-session completion review with the full required roster.
Use only Kiro or Copilot for Anthropic reviews. Verify the served model, backend and required effort.
Pause this PRD if a required route is unavailable.

- Allow path validation: No dependencies (foundation).

## Test Strategy

Run the regression cases below in `skills/run-agoge/scripts/test_target_snapshot_compare.py`. The original observation follows.

```
**Evidence (confirmed).** `--allow x/./untr` and `untr//u.txt`: rc 1, violation listed, no message. The docstring says a `.` part is rejected.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_reject_invalid_allow_components` in `skills/run-agoge/scripts/test_target_snapshot_compare.py`. Reject a//b, a/./b, dir/. and ./dir//child with exit 2, no stdout and one stderr line quoting the original entry. Show ./dir/, dir/ and ././dir still exempt a changed child. Keep .//abs/f, absolute paths and parent components invalid. - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_compare.py -k reject_invalid_allow_components` fails on the reported defect before the change. If the premise no longer holds, skip the edit and report the evidence.
- [ ] In `skills/run-agoge/scripts/target_snapshot.py`, after stripping leading ./ components, reject a dot or empty interior component and a final dot. Permit one trailing slash for directories. Preserve rejection of absolute, empty and parent paths. Exit 2 with a single diagnostic quoting the original entry for newly rejected forms. Align the helper docstring, module description and compare help with the rule. (depends on: the regression test) - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_compare.py -k reject_invalid_allow_components` passes.
- [ ] Add `- **run-agoge**: compare rejects empty and dot components inside --allow paths instead of silently ignoring them` under [Unreleased] / Fixed in CHANGELOG.md. (depends on: the fix) - Acceptance: `rg -F -- 'compare rejects empty and dot components inside --allow paths instead of silently ignoring them' CHANGELOG.md` finds the entry.

## Success Criteria

- `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_compare.py -k reject_invalid_allow_components` passes and `dev/bin/release-checks` reports no failures.
