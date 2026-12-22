---
design: skip
default_model: sonnet
model_tier_rationale: mechanical type checks with an exact message per field, every case pinned by a parametrized test
---
# A malformed snapshot file can pass compare, crash it, or give a false violation

Source: agoge run 2026-11-25, finding 2 of 18 (MEDIUM, verified, lanes heidi and wendy), `docs/dev/project-management/audit-results/agoge-2026-11-25.md`. Decision: accepted, option 1 (validate the full shape). Also decides finding 5 of `agoge-2026-11-29.md` (repeat).

## Problem

The `[Unreleased]` CHANGELOG says compare "rejects a snapshot with a missing or wrongly typed field". `_load` in `target_snapshot.py` checks only the top-level field types. It does not check the nested `head`, the type of each ref id, the element types of the lists, the value types of the dicts, the range of `ignored_overflow`, or the nested submodule snapshots. So `head` without `commit` passes as `unchanged`, `head: {}` exits with `unexpected KeyError`, an int ref id exits with `unexpected TypeError`, and an int `dirty` value gives a false `tracked` violation.

Only the master writes these files, so the risk is corruption more than attack. But the CHANGELOG entry is false, and a corrupted snapshot can read as "unchanged".

## Solution

Move the shape checks of `_load` into `_check_shape(data, path)`, and call it from `_load` before the existing `belongs to another repo` check. Every failure raises `Fail` with the message format `_load` already uses, `snapshot <path> is malformed: <field>`, exit 2:

- `head`: a dict whose `ref` is `str` or `None` and whose `commit` is a `str` matching `[0-9a-f]{40}|[0-9a-f]{64}`; else `is malformed: head`.
- `worktrees`, `untracked`, `ignored`: every element is a `str`; else `is malformed: <field>`.
- `worktree_heads`, `dirty`, `untracked_fingerprints`, `gitdir`: every value is a `str`; else `is malformed: <field>`.
- `refs`: a name or id that is not a `str` raises the existing `snapshot <path> has a malformed ref`, checked before the regex.
- `ignored_overflow`, when present: `type(...) is int` and greater than the module attribute `IGNORED_FILE_CAP`, read at call time; else `is malformed: ignored_overflow`.
- `submodules`: every value is checked with `_check_shape(value, path)` (version, fields, types; not the repo identity); any `Fail` from a nested check is re-raised as `snapshot <path> is malformed: submodules`.

The existing checks and their messages stay as they are. The element and value checks run before the existing `untracked_fingerprints` membership check, so a non-string element of `untracked` reads as `is malformed: untracked`.

## Requirements

### Must have
- Each mutation in the Test Strategy exits 2 with exactly one stderr line, `target_snapshot: snapshot <file> is malformed: <field>` or `target_snapshot: snapshot <file> has a malformed ref`, and no stdout.
- A snapshot that `snapshot` wrote still loads: every existing test passes.
- `CHANGELOG.md` `[Unreleased]` `### Fixed`: `- **run-agoge**: target compare also rejects a snapshot whose nested fields, list entries or submodule snapshots are malformed, instead of passing it or crashing`.

### Nice to have
- None.

## Implementation

### Module: snapshot loading
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_compare.py`, `CHANGELOG.md`
- **Responsibility**: refuse any snapshot file whose shape `compare` cannot trust.
- **Exports**: none
- New symbols: `test_malformed_nested_snapshot_field_is_rejected_by_name`, `_check_shape`
- **Risk**: a rule that is too strict rejects a valid snapshot; the existing tests that load real snapshots catch that.

### Dependencies
- snapshot loading: No dependencies (foundation)

## Test Strategy

One parametrized test over the mutations below. The base snapshot comes from `_snap` on a copy of `template_target` with an untracked `scratch.txt` and an edited `notes.txt`, so `untracked` and `dirty` each hold one entry. Expected field per mutation:

| mutation | expected message |
|---|---|
| delete `head.commit` | `is malformed: head` |
| `head` = `{}` | `is malformed: head` |
| `head.ref` = 1 | `is malformed: head` |
| first ref id = 7 | `has a malformed ref` |
| `dirty["notes.txt"]` = 1 | `is malformed: dirty` |
| `untracked` = `["scratch.txt", 1]` | `is malformed: untracked` |
| `ignored` = `[1]` | `is malformed: ignored` |
| `worktrees` = `[1]` | `is malformed: worktrees` |
| `worktree_heads` = `{"x": 1}` | `is malformed: worktree_heads` |
| first `gitdir` value = `[]` | `is malformed: gitdir` |
| `ignored_overflow` = -1 | `is malformed: ignored_overflow` |
| `submodules` = `{"sub": {}}` | `is malformed: submodules` |
| `submodules` = `{"sub": <copy of the snapshot with one ref id set to 7>}` | `is malformed: submodules` |

Evidence from the run:

```
- `head` without `commit`: rc=0, `unchanged`.
- `head: {}`: rc=2, `unexpected KeyError: "'ref'"`.
- ref oid int: rc=2, `unexpected TypeError`.
- `dirty` value int: rc=1, a false `tracked` violation.
- A submodule entry `{}`, or one with bad refs: rc=1 `submodule`, never "malformed".
- `ignored_overflow` -1: rc=0.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_malformed_nested_snapshot_field_is_rejected_by_name` in `skills/run-agoge/scripts/test_target_snapshot_compare.py`, parametrized over 13 mutations of a base snapshot. The base comes from `_snap` on a copy of `template_target` with an untracked `scratch.txt` and an edited `notes.txt`, so `untracked` and `dirty` each hold one entry. Each case writes the mutated snapshot to `snaps/`, runs `compare` through `_run`, calls `_assert_exit2`, and asserts empty stdout and that the one stderr line equals `target_snapshot: snapshot <file> is malformed: <field>`, or `target_snapshot: snapshot <file> has a malformed ref` for the ref-id case. Mutation and expected field: delete `head.commit` gives `head`; `head` set to `{}` gives `head`; `head.ref` set to 1 gives `head`; the first ref id set to 7 gives `has a malformed ref`; `dirty["notes.txt"]` set to 1 gives `dirty`; `untracked` set to `["scratch.txt", 1]` gives `untracked`; `ignored` set to `[1]` gives `ignored`; `worktrees` set to `[1]` gives `worktrees`; `worktree_heads` set to `{"x": 1}` gives `worktree_heads`; the first `gitdir` value set to `[]` gives `gitdir`; `ignored_overflow` set to -1 gives `ignored_overflow`; `submodules` set to `{"sub": {}}` gives `submodules`; `submodules` set to `{"sub": <a copy of the base snapshot with one ref id set to 7>}` gives `submodules` - Acceptance: `pytest -k malformed_nested_snapshot_field` fails on the unmodified script.
- [ ] Add `_check_shape(data, path)` holding the version, field, type, ref and overflow checks of `_load`, with their messages unchanged, plus these rules, each raising `Fail` with `snapshot <path> is malformed: <field>`: `head` is a dict whose `ref` is a `str` or `None` and whose `commit` is a `str` matching `[0-9a-f]{40}|[0-9a-f]{64}`; every element of `worktrees`, `untracked` and `ignored` is a `str`; every value of `worktree_heads`, `dirty`, `untracked_fingerprints` and `gitdir` is a `str`; `ignored_overflow`, when present, is an `int` by `type(...) is int` and greater than the module attribute `IGNORED_FILE_CAP`, read at call time; every value of `submodules` passes `_check_shape(value, path)`, and any `Fail` from that nested call is re-raised as `snapshot <path> is malformed: submodules`. A ref name or id that is not a `str` raises the existing `snapshot <path> has a malformed ref`, checked before the regex. The element and value checks run before the existing `untracked_fingerprints` membership check. `_load` calls `_check_shape`, then keeps the `belongs to another repo` check (depends on: previous task) - Acceptance: `pytest -k malformed_nested_snapshot_field` passes and `pytest skills/run-agoge/scripts/test_target_snapshot_compare.py` passes.
- [ ] Add the `CHANGELOG.md` entry under `[Unreleased]` `### Fixed`: `- **run-agoge**: target compare also rejects a snapshot whose nested fields, list entries or submodule snapshots are malformed, instead of passing it or crashing` - Acceptance: `rg -F "nested fields, list entries or submodule snapshots are malformed" CHANGELOG.md` hits.

## Success Criteria

- `pytest -k malformed_nested_snapshot_field` passes; the full suite passes under `dev/bin/release-checks`.
