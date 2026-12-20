---
design: skip
default_model: opus
model_tier_rationale: byte-level contract between git config output, surrogate-escaped names and the GIT_CONFIG_KEY environment
---
# Disable filters with non-UTF-8 names during snapshot and compare

Source: agoge run 2026-11-25, finding 1 of 18 (HIGH, verified, lane trudy), `docs/dev/project-management/audit-results/agoge-2026-11-25.md`. Decision: accepted, option 1 (discover on bytes).

## Problem

`target_snapshot.py` disables the target repository's filter drivers in both snapshot and compare. Git's locale-sensitive config search can omit names containing non-UTF-8 bytes, leaving those drivers without disabling overrides.

Scope: patch filter discovery, verify it with inert unit fixtures, and update the changelog.

## Solution

Discover filter drivers without a git regex. `_own_filter_overrides` runs `git config --includes --null --name-only --list` (same `_run_git` call, same `_STATIC_OVERRIDES`, `allow_fail=True`). Exit 0 is success; any other exit raises `Fail("git config filter discovery failed: <first stderr line or 'exit N'>")`, as today. Split stdout on NUL, decode each name with `os.fsdecode` (surrogateescape), and keep the names that match the Python pattern `_FILTER_KEY_REGEX` (`^filter\..*\.(clean|process|required)$`). Strip the `filter.` prefix and the final `.<prop>` with `rsplit(".", 1)` as today. The driver names stay surrogate-escaped `str` all the way to `GIT_CONFIG_KEY_<n>`, where `subprocess` encodes them back to the original bytes.

Update the `_own_filter_overrides` docstring: discovery is one unscoped `git config --list`, matched in Python, so no locale can hide a key from it.

## Requirements

### Must have
- Discovery emits disabling overrides for every declared driver, including names with non-UTF-8 bytes, regardless of locale.
- Every existing test in `test_target_snapshot_programs.py` still passes.
- `CHANGELOG.md` `[Unreleased]` `### Fixed`: `- **run-agoge**: target snapshot and compare no longer run a repo's filter driver whose name holds bytes that are not valid UTF-8`.

### Nice to have
- None.

## Implementation

### Module: filter discovery
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_programs.py`, `CHANGELOG.md`
- **Responsibility**: find every filter driver the repo declares, whatever bytes its name holds.
- **Exports**: none
- New symbols: `test_filter_discovery_preserves_non_utf8_names`
- **Risk**: `git config --list` reads all config keys. Assert that the disabling override keys retain the original driver bytes.

### Dependencies
- filter discovery: No dependencies. Land this before PRD 00051 as ordered in the worktree plan.

## Test Strategy

Mock `_run_git` at the discovery boundary. Return inert config key bytes for the list request and an empty result for the old search. Assert the exact disabling overrides, including byte preservation, and exclude unrelated keys. The new regression test must fail against the old implementation and pass with the patch. Use inert unit fixtures for mutation testing and review.

## Tasks

### Phase 0: Fix
- [ ] Add `test_filter_discovery_preserves_non_utf8_names` in `skills/run-agoge/scripts/test_target_snapshot_programs.py` using the mock in Test Strategy. Check the disabling overrides for both a non-UTF-8 name and an ordinary name. Acceptance: `pytest -k non_utf8_name` fails on the unmodified script.
- [ ] In `_own_filter_overrides`, replace the `--get-regexp` call with `git config --includes --null --name-only --list` and select names in Python with `_FILTER_KEY_REGEX` after `os.fsdecode`; exit 0 is success, any other exit raises the existing `git config filter discovery failed: <detail>` failure; update its docstring (depends on: previous task) - Acceptance: `pytest -k non_utf8_name` passes and `pytest skills/run-agoge/scripts/test_target_snapshot_programs.py` passes.
- [ ] Add the `CHANGELOG.md` entry under `[Unreleased]` `### Fixed`: `- **run-agoge**: target snapshot and compare no longer run a repo's filter driver whose name holds bytes that are not valid UTF-8` - Acceptance: `rg -F "filter driver whose name holds bytes that are not valid UTF-8" CHANGELOG.md` hits.

## Success Criteria

- `pytest -k non_utf8_name` passes; the full suite passes under `dev/bin/release-checks`.
