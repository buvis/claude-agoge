---
design: skip
default_model: sonnet
model_tier_rationale: two local predicate changes with exact violation paths, each pinned by a test against real git worktrees
---
# Linked worktree state is unchecked: the main checkout's HEAD from a linked target, and per-worktree files in the git dir

Source: agoge run 2026-11-25, findings 6 and 10 of 18 (MEDIUM and LOW, verified, lane heidi), `docs/dev/project-management/audit-results/agoge-2026-11-25.md`. Decision: finding 6 accepted, option 1 (skip by path, not by position); finding 10 accepted, option 1 (fingerprint `config.worktree`, `locked`, `index`, `refs/`); the human approved them as one cluster.

## Problem

`_snapshot_worktrees` in `target_snapshot.py` records the HEAD of every worktree except the first entry of `git worktree list`. The code assumes that entry is the target, but git always lists the main worktree first. When the target is a linked worktree, the main worktree's HEAD is never recorded, so a branch switch or a detached checkout in the main worktree passes `compare` as `unchanged`.

`_gitdir_files` skips the whole `.git/worktrees/` directory; only each linked worktree's HEAD is checked. So a lane can stage a file in a linked worktree, plant `core.hooksPath` in its `config.worktree`, create `refs/worktree/*` or `refs/bisect/*` refs, or lock it, and `compare` reports `unchanged`. `config.worktree` is part of the stated config contract.

## Solution

1. `_snapshot_worktrees(repo)` records `HEAD`/`branch`/`detached` lines for every worktree whose `os.path.realpath(<listed path>)` is not `os.path.realpath(repo)`, instead of skipping by position (`len(worktrees) > 1`). Keys stay the paths exactly as git lists them.
2. `_gitdir_files` fingerprints, under `worktrees/<name>/`, the entries `config.worktree`, `locked`, `index` and everything under `refs/`. Every other path under `worktrees/` stays unchecked. `worktrees` stays in `GITDIR_UNCHECKED`; the walk makes an exception for those four names only, so `test_every_gitdir_entry_is_checked_or_listed` keeps its meaning. The gitdir violation path is the path relative to the common git dir, such as `worktrees/wt/config.worktree`.
3. Module docstring: replace "Each linked worktree's HEAD" with "Each worktree's HEAD other than the target's own, each linked worktree's `config.worktree`, `locked`, `index` and `refs/` in the git dir" and add that a linked worktree's own work-tree files are not checked.

## Requirements

### Must have
- Target is a linked worktree `wt`; after the snapshot, the main worktree checks out branch `other`: compare exits 1 and its only violation kind is `worktree-head`, with the main worktree's path.
- A snapshot taken from `wt` records the main worktree's path in `worktree_heads` and not `wt`'s own.
- Target is the main worktree with a linked worktree `wt`: each of `config --worktree core.hooksPath`, `update-ref refs/worktree/x`, `update-ref refs/bisect/bad`, `worktree lock`, and staging a new file in `wt` gives a `gitdir` violation with the paths `worktrees/wt/config.worktree`, `worktrees/wt/refs/worktree/x`, `worktrees/wt/refs/bisect/bad`, `worktrees/wt/locked` and `worktrees/wt/index` respectively.
- Every existing worktree test passes unchanged (a same-tree `checkout --detach` in a linked worktree leaves its index bytes unchanged; checked on git 2.56.1 on 2026-12-10).
- `CHANGELOG.md` `[Unreleased]` `### Fixed`: `- **run-agoge**: target compare reports a checkout in the main worktree when the target is a linked worktree, and changes to a linked worktree's config.worktree, lock, index and per-worktree refs`.

### Nice to have
- None.

## Implementation

### Module: worktree checks
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_repo_state.py`, `CHANGELOG.md`
- **Responsibility**: check every worktree the target shares a git dir with, whichever one is the target.
- **Exports**: none
- New symbols: `test_branch_switch_in_main_worktree_is_reported_from_linked_target`, `test_linked_worktree_private_state_is_gitdir_violation`
- **Risk**: if `realpath` of git's listed path does not match `realpath(repo)` (for example `/private/tmp` against `/tmp`), the target records its own HEAD too; harmless for compare, and the first test asserts it does not happen. Git could rewrite a linked worktree's `index` on its own; with `--no-optional-locks` it should not.

### Dependencies
- worktree checks: No dependencies (foundation)

## Test Strategy

`extensions.worktreeConfig` must be set to `true` in the main repo before the snapshot, or `config --worktree` refuses. Evidence from the run:

```
`snapshot c9/m-wt` recorded `worktree_heads` keys holding only `m-wt`. Then `checkout -q other`
ran in the main worktree. `compare` gave rc=0 `unchanged`. A detached checkout also gave rc=0.

With `<repo>` = main, each of these gave compare rc=0 `unchanged`: a staged file in the linked
worktree, a tracked edit there, `config --worktree core.hooksPath /tmp/evil`,
`update-ref refs/worktree/x`, `refs/bisect/bad`, `worktree lock`, and a new untracked file.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_branch_switch_in_main_worktree_is_reported_from_linked_target` in `skills/run-agoge/scripts/test_target_snapshot_repo_state.py`: copy `template_target`; `git branch other`; `git worktree add -q --detach <tmp>/wt HEAD`; `_snap` with `wt` as target; the snapshot's `worktree_heads` keys, mapped through `os.path.realpath`, contain `realpath(target)` and not `realpath(wt)`; `git checkout -q other` in the main worktree; `_compare` against `wt` exits 1 and the violation kinds equal `["worktree-head"]` - Acceptance: `pytest -k branch_switch_in_main_worktree_is_reported_from_linked_target` fails on the unmodified script.
- [ ] In `_snapshot_worktrees`, record the `HEAD`, `branch` and `detached` lines for each worktree whose `os.path.realpath(<listed path>)` differs from `os.path.realpath(repo)`, instead of skipping the first entry by position; the keys stay the paths exactly as git lists them (depends on: previous task) - Acceptance: `pytest -k branch_switch_in_main_worktree_is_reported_from_linked_target` passes.
- [ ] Add `test_linked_worktree_private_state_is_gitdir_violation`, parametrized over five changes made in linked worktree `wt` after `_snap` of the main worktree (with `extensions.worktreeConfig=true` set before the snapshot): `config --worktree core.hooksPath /x` expects path `worktrees/wt/config.worktree`; `update-ref refs/worktree/x HEAD` expects `worktrees/wt/refs/worktree/x`; `update-ref refs/bisect/bad HEAD` expects `worktrees/wt/refs/bisect/bad`; `worktree lock <wt>` (run in main) expects `worktrees/wt/locked`; writing and staging `new.txt` in `wt` expects `worktrees/wt/index`; `_compare` exits 1 and some violation has kind `gitdir` and the expected path; the test also asserts that `target_snapshot.__doc__`, with whitespace collapsed to single spaces, contains `Each worktree's HEAD other than the target's own` (depends on: previous task) - Acceptance: `pytest -k linked_worktree_private_state_is_gitdir_violation` fails on the unmodified script.
- [ ] In `_gitdir_files`, fingerprint `worktrees/<name>/config.worktree`, `worktrees/<name>/locked`, `worktrees/<name>/index` and every file under `worktrees/<name>/refs/`, keeping every other `GITDIR_UNCHECKED` path skipped (`worktrees` stays in `GITDIR_UNCHECKED`; the walk makes an exception for those four names only); the violation path is relative to the common git dir, such as `worktrees/wt/config.worktree`. In the module docstring replace "Each linked worktree's HEAD" with "Each worktree's HEAD other than the target's own, each linked worktree's `config.worktree`, `locked`, `index` and `refs/` in the git dir", and add a sentence saying that a linked worktree's own work-tree files are not checked (depends on: previous task) - Acceptance: `pytest -k linked_worktree_private_state_is_gitdir_violation` passes and `pytest skills/run-agoge/scripts/test_target_snapshot_repo_state.py` passes.
- [ ] Add to `CHANGELOG.md` under `[Unreleased]` `### Fixed` the entry `- **run-agoge**: target compare reports a checkout in the main worktree when the target is a linked worktree, and changes to a linked worktree's config.worktree, lock, index and per-worktree refs` - Acceptance: `rg -F "checkout in the main worktree when the target is a linked worktree" CHANGELOG.md` hits.

## Success Criteria

- `pytest -k "branch_switch_in_main_worktree_is_reported_from_linked_target or linked_worktree_private_state_is_gitdir_violation"` passes; the full suite passes under `dev/bin/release-checks`.
