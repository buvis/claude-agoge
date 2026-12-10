---
design: skip
model_tier_rationale: docs-only change to one CHANGELOG line
---
# The snapshot format change reads like a breaking change with no breaking label

Source: agoge run 2026-11-25, finding 15 of 18 (LOW, verified, lane wendy), `docs/dev/project-management/audit-results/agoge-2026-11-25.md`. Decision: accepted, option 2 (keep a patch bump, reword the entry so it says snapshots are run-local).

## Problem

The `[Unreleased]` `### Changed` entry for the ignored-file cap ends with "older snapshots must be retaken (snapshot version 5)". It has no breaking label, `plugin.json` and `marketplace.json` still say 0.3.1, and nothing forces a minor bump at release. A reader of the entry cannot tell whether an upgrade breaks anything. In fact it breaks nothing: snapshots live in the master's scratch directory for one run, so no snapshot outlives a plugin upgrade, and a patch release stays honest.

## Solution

In `CHANGELOG.md`, `[Unreleased]` `### Changed`, replace the text "older snapshots must be retaken (snapshot version 5)" with "a snapshot from an older version is refused (snapshot version 5), which affects no upgrade because snapshots live only for one run". Change nothing else. No version bump in this PRD.

## Requirements

### Must have
- The `CHANGELOG.md` entry carries the new wording, and the old wording is gone.

### Nice to have
- None.

## Implementation

### Module: changelog
- **Location**: `CHANGELOG.md`
- **Responsibility**: tell the release reader that the snapshot format change needs no breaking bump.
- **Exports**: none
- New symbols: none
- **Risk**: under strict semver any format change is breaking; the user chose the patch reading on 2026-12-10.

### Dependencies
- changelog: No dependencies (foundation)

## Test Strategy

Docs only; the `rg` checks in the task are the test. Evidence from the run:

```
Both manifests say "version": "0.3.1", and v0.3.1 points to 8272b8e. A v4 snapshot gives
`is not version 5`, rc 2.
```

## Tasks

### Phase 0: Fix
- [ ] In `CHANGELOG.md` `[Unreleased]` `### Changed`, replace "older snapshots must be retaken (snapshot version 5)" with "a snapshot from an older version is refused (snapshot version 5), which affects no upgrade because snapshots live only for one run" - Acceptance: `rg -F "snapshots live only for one run" CHANGELOG.md` hits and `rg -F "older snapshots must be retaken" CHANGELOG.md` finds nothing.

## Success Criteria

- `rg -F "snapshots live only for one run" CHANGELOG.md` hits; the full suite passes under `dev/bin/release-checks`.
