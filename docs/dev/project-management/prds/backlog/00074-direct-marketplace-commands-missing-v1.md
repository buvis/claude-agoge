---
design: skip
model_tier_rationale: exact documentation commands and a manifest-based assertion
---
# Documented install and update commands fail after adding the marketplace directly from this repo

Source: Agoge run 2026-12-23, finding 9 of 17 (MEDIUM, verified, wendy), `docs/dev/project-management/audit-results/agoge-2026-12-23.md`.

## Problem

The alternative README section only adds the marketplace. The install and update commands elsewhere use the other marketplace name. A direct installation fails when users copy those commands.

## Solution

After `/plugin marketplace add buvis/claude-agoge` show `/plugin install agoge@claude-agoge` in that block. Then show `/plugin update agoge@claude-agoge` as the later update command. Keep the buvis-plugins route unchanged.

## Requirements

### Must have
- Show all three commands for direct installation and update. Preserve the normal marketplace route.

### Nice to have
- None.

## Implementation

### Module: Direct installation
- **Location**: `README.md`, `skills/run-agoge/scripts/test_agoge_registry.py`
- **Responsibility**: Give each marketplace its own install and update instructions.
- **Exports**: No new public interfaces.
- New symbols: `test_match_direct_marketplace_commands`
- **Risk**: A global text search can pass on commands in the wrong section. Scope the check to each route.

### Dependencies
Run through Autopilot on a verified Codex host. Check the controller and task tools first.
Let Autopilot select the lane. Require fresh-session completion review with the full required roster.
Use only Kiro or Copilot for Anthropic reviews. Verify the served model, backend and required effort.
Pause this PRD if a required route is unavailable.

- Direct installation: No dependencies (foundation).

## Test Strategy

Run the regression cases below in `skills/run-agoge/scripts/test_agoge_registry.py`. The original observation follows.

```
**Evidence (confirmed, local-path add; GitHub add not run).** After `marketplace add`, `claude plugin install agoge@buvis-plugins` exit 1 "not found"; `agoge@claude-agoge` succeeded.
```

## Tasks

### Phase 0: Document
- [ ] Add `test_match_direct_marketplace_commands` in `skills/run-agoge/scripts/test_agoge_registry.py`. Read the marketplace name and plugin name from `.claude-plugin/marketplace.json`. Require the direct section alone to contain the add, matching install and matching update commands in that order. Check that the normal route retains agoge@buvis-plugins. Do not install a plugin or change local settings. - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_agoge_registry.py -k match_direct_marketplace_commands` fails on the reported defect before the change. If the premise no longer holds, skip the edit and report the evidence.
- [ ] In `README.md`, after `/plugin marketplace add buvis/claude-agoge` show `/plugin install agoge@claude-agoge` in that block. Then show `/plugin update agoge@claude-agoge` as the later update command. Keep the buvis-plugins route unchanged. (depends on: the regression test) - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_agoge_registry.py -k match_direct_marketplace_commands` passes.

## Success Criteria

- `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_agoge_registry.py -k match_direct_marketplace_commands` passes and `dev/bin/release-checks` reports no failures.
