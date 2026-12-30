---
design: skip
default_model: sonnet
model_tier_rationale: exact diagnostic from 00065 and CLI assertions for existing rejections
---
# An absolute or empty --allow path is refused with a message about '.' and '..'

Source: Agoge run 2026-12-23, finding 13 of 17 (LOW, verified, walter), `docs/dev/project-management/audit-results/agoge-2026-12-23.md`.

## Problem

An absolute path or an empty entry gets a message about dots. It contradicts the repo-relative input rule in 00065 and leaves the empty value invisible.

## Solution

Use the diagnostic from 00065 for empty, absolute and parent paths. Raise `Fail(f"--allow {entry!r} must be a repo-relative path without '..'")` for these inputs. Keep exit 2. Leave the accepted path set unchanged.

## Requirements

### Must have
- Identify the repo-relative path rule, show the original quoted value and preserve exit 2.
- Add `- **run-agoge**: compare identifies invalid repo-relative --allow paths and quotes empty input` under [Unreleased] / Fixed in CHANGELOG.md.

### Nice to have
- None.

## Implementation

### Module: Allow error messages
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_compare.py`, `CHANGELOG.md`
- **Responsibility**: Report the repo-relative rule for already rejected input.
- **Exports**: No new public interfaces.
- New symbols: `test_explain_invalid_allow_path`
- **Risk**: Checking that stderr contains the input is vacuous for the empty string. Assert the entire diagnostic.

### Dependencies
Run through Autopilot on a verified Codex host. Check the controller and task tools first.
Let Autopilot select the lane. Require fresh-session completion review with the full required roster.
Use only Kiro or Copilot for Anthropic reviews. Verify the served model, backend and required effort.
Pause this PRD if a required route is unavailable.

- Allow error messages: No dependencies (foundation).

## Test Strategy

Run the regression cases below in `skills/run-agoge/scripts/test_target_snapshot_compare.py`. The original observation follows.

```
**Evidence (confirmed).** `--allow /abs` rc 2: `--allow path must not contain '.' or '..': /abs`. An empty value prints nothing after the colon.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_explain_invalid_allow_path` in `skills/run-agoge/scripts/test_target_snapshot_compare.py`. Check /abs, an empty argument, .//abs and ../f. Require empty stdout, exit 2 and the exact single line `target_snapshot: --allow {entry!r} must be a repo-relative path without '..'` with each original value substituted. Verify the empty value appears as two quotes. Keep valid relative entries working. - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_compare.py -k explain_invalid_allow_path` fails on the reported defect before the change. If the premise no longer holds, skip the edit and report the evidence.
- [ ] In `skills/run-agoge/scripts/target_snapshot.py`, use the following diagnostic for empty, absolute and parent paths. Raise `Fail(f"--allow {entry!r} must be a repo-relative path without '..'")` for these inputs. Keep exit 2. Leave the accepted path set unchanged. (depends on: the regression test) - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_compare.py -k explain_invalid_allow_path` passes.
- [ ] Add `- **run-agoge**: compare identifies invalid repo-relative --allow paths and quotes empty input` under [Unreleased] / Fixed in CHANGELOG.md. (depends on: the fix) - Acceptance: `rg -F -- 'compare identifies invalid repo-relative --allow paths and quotes empty input' CHANGELOG.md` finds the entry.

## Success Criteria

- `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_compare.py -k explain_invalid_allow_path` passes and `dev/bin/release-checks` reports no failures.
