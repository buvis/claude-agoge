---
design: skip
default_model: sonnet
model_tier_rationale: one input-normalizing function with exact rules, pinned by CLI-level tests
---
# compare --allow silently ignores ./path and absolute paths

Source: agoge run 2026-11-29, finding 14 of 16 (LOW, verified, lane walter), `docs/dev/project-management/audit-results/agoge-2026-11-29.md`. Decision: accepted 2026-12-11, option 1 (strip `./`; reject absolute and `..` entries).

## Problem

`compare --allow` in `target_snapshot.py` matches only repo-relative paths without a leading `./`. `--allow ./f2` and `--allow /abs/repo/f2` are accepted and exempt nothing, so a manual user gets a false "changed" alarm with no hint why. The skill itself passes only clean relative paths. The failure is on the safe side: nothing is hidden.

## Solution

Add `_normalize_allow(entry: str) -> str` to `target_snapshot.py`. It removes every leading `./`; then raises `Fail(f"--allow {entry!r} must be a repo-relative path without '..'")` when the result is empty or `.`, is absolute (`os.path.isabs`), or has a `..` component (`".." in result.split("/")`). `run()` passes `{_normalize_allow(a) for a in args.allow}` to `compare` instead of `set(args.allow)`. The `--help` text and the module docstring line that describes `--allow` say: repo-relative, a leading `./` is accepted, absolute and `..` paths exit 2.

## Requirements

### Must have
- `--allow ./f` exempts `f`, with or without a trailing slash on a directory.
- `--allow /abs/path` and `--allow ../x` and `--allow .` exit 2 with one stderr line that names the entry.
- Existing `--allow` tests pass.
- `CHANGELOG.md` `[Unreleased]` `### Fixed`: `- **run-agoge**: compare --allow now accepts a leading "./" and rejects absolute and ".." paths instead of silently ignoring them`.

### Nice to have
- None.

## Implementation

### Module: compare command
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_compare.py`, `CHANGELOG.md`
- **Responsibility**: turn every `--allow` form into the intended exemption or a clear error.
- **Exports**: none
- New symbols: `_normalize_allow`, `test_allow_accepts_leading_dot_slash`, `test_allow_rejects_absolute_and_parent_paths`
- **Risk**: a caller that passes an absolute path today gets exit 2 instead of a silent no-op (none in the skill).

### Dependencies
- compare command: No dependencies (foundation)

## Test Strategy

Evidence from the run:

```
--allow ./f2 --allow ./untr1 and --allow $R/f2 both returned rc=1 and still listed tracked:f2 and
untracked-removed:untr1. a6d6767 gives the same result.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_allow_accepts_leading_dot_slash` in `skills/run-agoge/scripts/test_target_snapshot_compare.py`, shaped like `test_allowed_path_is_not_tracked_removed_or_touched`: snapshot, change `notes.txt` and delete `scratch.txt`, then `_compare` with `allow=("./notes.txt", "./scratch.txt")` returns code 0 with no violation - Acceptance: `pytest -k allow_accepts_leading_dot_slash` fails on the unmodified script.
- [ ] Add `test_allow_rejects_absolute_and_parent_paths` in the same file, parametrized over `"/abs/f"`, `"../f"`, `"a/../f"` and `"."`: `_run(tmp_path, env, "compare", str(target), str(before), "--allow", entry)` then `_assert_exit2(result)` and `entry` appears in `result.stderr` - Acceptance: `pytest -k allow_rejects_absolute_and_parent_paths` fails on the unmodified script.
- [ ] Add `_normalize_allow(entry: str) -> str` to `target_snapshot.py`: it removes every leading `./`, then raises `Fail(f"--allow {entry!r} must be a repo-relative path without '..'")` when the result is empty or `.`, is absolute (`os.path.isabs`), or has a `..` component (`".." in result.split("/")`); otherwise it returns the result. `run()` passes `{_normalize_allow(a) for a in args.allow}` to `compare` in place of `set(args.allow)`. The `--help` text of `--allow` and the module docstring line that describes `--allow` say: repo-relative, a leading `./` is accepted, absolute and `..` paths exit 2 (depends on: previous tasks) - Acceptance: `pytest -k "allow_accepts_leading_dot_slash or allow_rejects_absolute_and_parent_paths"` passes and `pytest skills/run-agoge/scripts/test_target_snapshot_compare.py` passes.
- [ ] Add to `CHANGELOG.md` under `[Unreleased]` `### Fixed` the entry `- **run-agoge**: compare --allow now accepts a leading "./" and rejects absolute and ".." paths instead of silently ignoring them` - Acceptance: `rg -F "compare --allow now accepts a leading" CHANGELOG.md` hits.

## Success Criteria

- Both new tests pass; the full suite passes under `dev/bin/release-checks`.
