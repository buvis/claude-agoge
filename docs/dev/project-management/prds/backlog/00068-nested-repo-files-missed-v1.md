---
design: skip
default_model: opus
model_tier_rationale: new traversal and category rules must preserve the cap, allow rules and link boundaries
---
# Writes inside an untracked or ignored nested git repo read as unchanged

Source: Agoge run 2026-12-23, finding 3 of 17 (MEDIUM, verified, heidi), `docs/dev/project-management/audit-results/agoge-2026-12-23.md`.

## Problem

Git can list an entire nested checkout as one directory. A constant directory fingerprint hides the loss of files inside it. The threat model covers accidental writes to untracked files and removal of ignored files.

## Solution

Expand nested working files in directory entries returned by the plain untracked and ignored listings. Keep the directory entry. Apply the enclosing category, existing untracked fingerprints and ignored name-only rules, including the cap. Exclude nested .git metadata. Never follow links, open special files or run Git inside a nested repo. Fail closed on an incomplete scan.

## Requirements

### Must have
- Report untracked edits and deletions at their nested file paths. Report ignored deletions below the cap. Preserve the ignored-content exception.
- Add `- **run-agoge**: compare checks files in untracked and ignored nested checkouts under the existing ignored-file limit` under [Unreleased] / Fixed in CHANGELOG.md.

### Nice to have
- None.

## Implementation

### Module: Nested working files
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`, `CHANGELOG.md`
- **Responsibility**: Apply the outer checkout’s file rules to nested working files.
- **Exports**: No new public interfaces.
- New symbols: `test_detect_nested_repo_writes`
- **Risk**: Expanding summaries from the directory-only listing would double count files. Keep the normal cap and submodule tests.

### Dependencies
Run through Autopilot on a verified Codex host. Check the controller and task tools first.
Let Autopilot select the lane. Require fresh-session completion review with the full required roster.
Use only Kiro or Copilot for Anthropic reviews. Verify the served model, backend and required effort.
Pause this PRD if a required route is unavailable.

- Nested working files: No dependencies (foundation).

## Test Strategy

Run the regression cases below in `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`. The original observation follows.

```
**Evidence (confirmed).** `git init <repo>/nest`, snapshot, delete `nest/keep.txt`, compare: rc 0, `violations=[]`. Same with `nest/` ignored.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_detect_nested_repo_writes` in `skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py`. Use a nested git init with a working file. Verify an untracked edit gives untracked-modified and deletion gives untracked-removed for nest/keep.txt. When nest/ is ignored below the cap, deletion gives ignored-removed and a content edit passes. Require exit 1 for removals, exit 0 for an unchanged tree and exact --allow handling. Include an external symlink and the existing cap-crossing nested directory case. - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py -k detect_nested_repo_writes` fails on the reported defect before the change. If the premise no longer holds, skip the edit and report the evidence.
- [ ] In `skills/run-agoge/scripts/target_snapshot.py`, expand nested working files in directory entries returned by the plain untracked and ignored listings. Keep the directory entry. Apply the enclosing category, existing untracked fingerprints and ignored name-only rules, including the cap. Exclude nested .git metadata. Never follow links, open special files or run Git inside a nested repo. Fail closed on an incomplete scan. (depends on: the regression test) - Acceptance: `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py -k detect_nested_repo_writes` passes.
- [ ] Add `- **run-agoge**: compare checks files in untracked and ignored nested checkouts under the existing ignored-file limit` under [Unreleased] / Fixed in CHANGELOG.md. (depends on: the fix) - Acceptance: `rg -F -- 'compare checks files in untracked and ignored nested checkouts under the existing ignored-file limit' CHANGELOG.md` finds the entry.

## Success Criteria

- `uv run --with pytest python -m pytest -q skills/run-agoge/scripts/test_target_snapshot_gitdir_limits.py -k detect_nested_repo_writes` passes and `dev/bin/release-checks` reports no failures.
