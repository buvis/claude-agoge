---
design: skip
model_tier_rationale: documentation and contract assertions for the current behavior
---
# Deleted ignored files go unreported above 20000 ignored files although SKILL.md says they fail the run

Source: Agoge run 2026-12-23, finding 8 of 17 (MEDIUM, verified, wendy), `docs/dev/project-management/audit-results/agoge-2026-12-23.md`.

## Problem

The run instructions promise detection of every ignored removal. The changelog only mentions nested directories. A baseline above 20000 ignored files can miss deletion of a single file such as .env.

## Solution

Qualify the ignored-removed rule in the skill and the existing [Unreleased] Changed entry. State that above 20000 ignored files in the before snapshot, only outermost ignored directories are checked for removal. Single files and nested directories can be missed. If only the after snapshot exceeds the cap, previously listed files are checked on disk. Keep the existing snapshot version and upgrade warning. Change no runtime behavior.

## Requirements

### Must have
- Both documents must distinguish a baseline over 20000 from a later crossing and name the deletions that can go undetected.

### Nice to have
- None.

## Implementation

### Module: Ignored file guidance
- **Location**: `skills/run-agoge/SKILL.md`, `skills/run-agoge/scripts/test_run_integrity.py`, `CHANGELOG.md`
- **Responsibility**: State exactly when a deletion can escape detection.
- **Exports**: No new public interfaces.
- New symbols: `test_document_ignored_baseline_limit`
- **Risk**: Confusing an over-limit baseline with a later crossing would undo the distinction established by PRD 00050.

### Dependencies
Run through Autopilot on a verified Codex host. Check the controller and task tools first.
Let Autopilot select the lane. Require fresh-session completion review with the full required roster.
Use only Kiro or Copilot for Anthropic reviews. Verify the served model, backend and required effort.
Pause this PRD if a required route is unavailable.

- Ignored file guidance: No dependencies (foundation).

## Test Strategy

Run the regression cases below in `skills/run-agoge/scripts/test_run_integrity.py`. The original observation follows.

```
**Evidence (confirmed).** 20104 ignored files: deleting `.env` gave exit 0, no violations. SKILL.md:167-169 says a removed ignored file fails the run. The module docstring states the limit.
```

## Tasks

### Phase 0: Document
- [ ] Add `test_document_ignored_baseline_limit` in `skills/run-agoge/scripts/test_run_integrity.py`. Check the comparison instructions and the unreleased cap entry separately after collapsing whitespace. Require the number, before condition, single-file and nested-directory limits, and after-only exception in both. Keep the existing overflow and crossing tests. - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_run_integrity.py -k document_ignored_baseline_limit` fails on the reported defect before the change. If the premise no longer holds, skip the edit and report the evidence.
- [ ] In `skills/run-agoge/SKILL.md`, qualify the ignored-removed rule in the skill and the existing [Unreleased] Changed entry. State that above 20000 ignored files in the before snapshot, only outermost ignored directories are checked for removal. Single files and nested directories can be missed. If only the after snapshot exceeds the cap, previously listed files are checked on disk. Keep the existing snapshot version and upgrade warning. Change no runtime behavior. Edit `CHANGELOG.md` in place. (depends on: the regression test) - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_run_integrity.py -k document_ignored_baseline_limit` passes.

## Success Criteria

- `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_run_integrity.py -k document_ignored_baseline_limit` passes and `dev/bin/release-checks` reports no failures.
