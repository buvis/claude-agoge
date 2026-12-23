# Agoge profile: claude-agoge

## Surfaces

All commands run from the repo root (lanes: from a clone of it in scratch). The product is a Claude Code plugin: markdown personas and prompts plus two stdlib-only Python helper scripts and their pytest suites. There is no application server, UI, or database.

**Change since the last recon (7336329..2a945c4).** PRDs 00048-00065. Code and CI diff: `target_snapshot.py`, `allocate_prd_number.py`, six test modules, `CHANGELOG.md`, `.github/workflows/test.yml`, new `renovate.json`.
- 00048 (ac56925): filter drivers are now discovered with `git config --list` and matched in Python, so non-UTF-8 names are caught.
- 00049 (fbcaea0): `_check_shape` validates nested snapshot fields and recurses into submodules.
- 00050 (74f02b7): `_ignored_violations` now takes `repo` and checks `lexists` when only the after snapshot is over 20000.
- 00052 (6cf9418): `_fingerprint` opens with `O_NONBLOCK|O_NOFOLLOW` and compares `fstat` to `lstat`; every git call has a 300 s timeout.
- 00055 (b3e740f): unreadable git-dir files are named by repo-relative path.
- 00059 (906a7de): `_gitdir_files` skips every top-level git-dir entry whose name starts with `sharedindex.`.
- 00062 (cb15589): new allocator error messages.
- 00064 (f7e0ba2): errors name the real git subcommand.
- 00065 (21c5f9a): `_normalize_allow` strips `./` and rejects absolute and `..` entries.

**Test suite (verified, green).**
- Command: `uv run --directory skills/run-agoge/scripts --with pytest python -m pytest -q -rs` (the pytest step of `dev/bin/release-checks`).
- Result at 2a945c4 (2026-12-23, scratch clone, Python 3.15.3, git 2.56.1, `PYTHONDONTWRITEBYTECODE=1`, `-p no:cacheprovider`): `341 passed, 2 skipped in 64.11s`. Slowest 2.03s (`test_git_call_blocked_on_fifo_include_times_out`). Last recon: 300 passed, 2 skipped in 73.44s.
- Both skips are APFS rejecting non-UTF-8 names (`Errno 92`): `test_target_snapshot_fingerprint.py:251`, `test_target_snapshot_gitdir_limits.py:70`.
- `def test_` counts: authorization_gate 23, registry 19, allocate_prd_number 27, prd_emission_contract 3, run_integrity 6, scratch_contract 7, sidecar_contract 5, snapshot_compare 25, snapshot_fingerprint 24, snapshot_gitdir_limits 23, snapshot_programs 16, snapshot_repo_state 28. Shared fixtures: `conftest.py`, `snapshot_fixtures.py`.
- Most snapshot tests call `target_snapshot.main` in-process; only calls that pass `timeout=` spawn the CLI.

**Lint gates (verified, green).** `uv run --with ruff ruff format --check --no-cache skills/run-agoge/scripts` -> `16 files already formatted`. `uv run --with ruff ruff check --no-cache skills/run-agoge/scripts` -> `All checks passed!`. Ruff is unpinned.

**CI.** `.github/workflows/test.yml`: ubuntu-latest + macos-latest, now Python **3.15** (was 3.12), actions pinned by SHA. `origin/master` = fc38122, 70 commits behind HEAD. Run 51178753799 on fc38122: success, both jobs. That covers PRD 00048 and earlier. The code commits for 00049, 00050, 00052, 00055, 00059, 00062, 00064 and 00065 have no CI run. No CI job tests a Python older than 3.15, and no minimum version was found in `README.md`, `AGENTS.md` or `ruff.toml` searches.

**CLI entry points (probed at 2a945c4 as real `python3 -I` subprocesses on scratch repos).**
- `python3 -I skills/run-agoge/scripts/target_snapshot.py {snapshot <repo> <out.json> | compare <repo> <before.json> [--allow <path>]...}`. `--help` exit 0. Snapshot exit 0. Compare on an untouched repo: exit 0, `unchanged`. Exit 1 changed, 2 cannot run.
  - Edited untracked file: `--allow ./untr` exit 0.
  - `--allow /abs` exit 2, but the message says `must not contain '.' or '..'`, which does not describe an absolute path.
  - `--allow x/./untr` is accepted and matches nothing (exit 1). The `_normalize_allow` docstring says a `.` component anywhere is rejected. The code rejects only the bare `.`.
- `python3 -I skills/run-agoge/scripts/allocate_prd_number.py <repo> <slug>`. Bare: usage, exit 2. Same slug twice: `00001-...`, `00002-...`, exit 0. `Bad_Slug`: one line, exit 2. It WRITES into `<repo>`; point it only at a scratch repo.
- `dev/bin/release`: needs sibling `../claude-plugins`, pulls, commits, tags. Do NOT run.
- Not probed by this recon: special files in the git dir, the allocator's symlink and non-directory backlog cases (covered by the green suite only).

**Prompt and contract surface (read, not executable).** `skills/run-agoge/SKILL.md`, `skills/run-agoge/references/*.md`, `agents/*.md`, `AGENTS.md`. Only the pytest hygiene suites pin these. Running the skill needs a live Claude Code session, and no lane can start one.

**Dev server / built server:** none (`git ls-files` shows no web, Node, Docker or SQL files). No port.

**Browser:** no browser surface. There is no page to drive.

**Database:** none. State is git repositories and files.

**External services:** none called by the code. Scripts need local `git` and Python 3 (`uv` for the gates). GitHub Actions is readable through `gh`.

**Host restrictions met during this recon (hooks on this machine; do not work around them, report the probe `unverified`).**
- warden refuses `mkfifo` and recursive `rm`. Use a fresh scratch directory instead of deleting.
- The autopilot write-scope fence refuses a write target given through a shell variable (`$SCRATCH/...`). Spell out the literal scratch path.
- aegis refuses a shell redirect into any path containing `docs/dev/project-management/`, scratch included, and refuses `tail`/`cat`/`head` on files.
- autopilot's PRD-location hook refused a command holding a `for ... done` loop. Write the calls one by one.

**Known and already decided (do not file again as new).**
- `docs/dev/project-management/meta/snapshot-threat-model.md` sets scope. Out of scope: concurrent-race adversaries, LFS or 100k+ loose-object cost, gitlinks under a symlinked parent, allocator rename and symlink races. A new finding needs an in-scope threat or a false statement in the CHANGELOG or docs.
- `prds/hold/`: 00054, 00057, 00058, 00061, 00063 (out of scope). 00051 (unreadable untracked directory skipped silently) and 00053 (linked-worktree state unchecked) are in scope but parked: the ledger shows fast-track outcome `branched`, and no fix is on master. Both are open defects at HEAD.

**Working tree at recon.** Only autopilot files were dirty (two modified `loop-metrics.jsonl`, deleted `state.json`, two untracked `reports/202612131002-*`).

## Per-specialist strategy

| Specialist | Verdict | Tactics / reason |
|---|---|---|
| walter | armed | Run both CLIs as a user would (`python3 -I ...`, `timeout` on every call, scratch repos). (1) `--allow` forms over tracked, untracked, ignored and touched: `./x`, `dir`, `dir/`, `/abs`, `../x`, `.`, empty, `a/./b`, `a//b`. Check the exit code and whether the message describes the actual fault; recon saw two gaps (see Surfaces). (2) Allocator messages after 00062: missing git (`env PATH=<scratch dir with python only>`), symlinked backlog, mode-555 backlog, non-repo, subdirectory: one accurate line, exit 2, no traceback. (3) Error naming after 00055 and 00064: a mode-000 file under `.git/hooks`, a corrupt index. (4) Run both scripts under `uv run --python 3.9` and `--python 3.12`; report older-Python results `mocked`. (5) Gates: the two ruff commands and pytest; baseline 341 passed, 2 skipped, ~64s. |
| heidi | armed | No database; the surface is the git contract. (1) 00059: a split-index repo (`core.splitIndex=true`, `splitIndex.sharedIndexExpire=now`) stays `unchanged` across snapshot and compare, in the main repo AND in a submodule and linked worktree, where shared index files sit below the git-dir root and the top-level-only skip may miss them. (2) 00050: before under and after over 20000 ignored files, with deleted files, deleted directories, symlinks, renamed case on APFS. (3) 00048: filter discovery through `--list`: names with `=`, space, dot, newline, mixed case, `includeIf`, submodule-only drivers; a marker file must never appear. (4) 00049: every snapshot the tool writes must pass `_check_shape` (unborn HEAD, detached HEAD, sha256 repo, submodule at unborn HEAD, non-UTF-8 ref via `git update-ref`). (5) Inherited `GIT_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE`, `GIT_COMMON_DIR`, `GIT_CONFIG_COUNT` must not change the result. (6) Stability under stat-dirty index, `core.untrackedCache`, `index.version=4`, `feature.manyFiles`. |
| judy | unarmed | No UX surface: `git ls-files` shows no HTML, Node or web project and no server, so a browser has nothing to drive. The only interfaces are two CLIs, which walter covers. |
| wendy | armed | (1) Check each new `[Unreleased]` Fixed line against behaviour: `--allow` (00065), "names the failing git command" (00064), the four allocator lines (00062), "no longer hangs ... 300 seconds exits 2" (00052), split-index (00059; test the "no longer fails" claim in a submodule), nested-field rejection (00049), deleted ignored file past the cap (00050). (2) The reworded Changed entry says snapshots live only for one run: check against SKILL.md steps. (3) Docstrings against code: `_normalize_allow` (mismatch seen), module docstring on ignored overflow. (4) Held 00051 and 00053: no CHANGELOG or doc line may claim those cases are detected. (5) Versions: plugin.json 0.3.1, newest tag v0.3.1, `[Unreleased]` non-empty. (6) CI truth: green run 51178753799 covers fc38122 only; HEAD is unrun. CI moved 3.12 -> 3.15 with no changelog or README statement of the supported Python: decide whether that is user-visible. Do not push or trigger CI. |
| peggy | armed | (1) Time `snapshot` and `compare` (peak RSS with `/usr/bin/time -l`) at 2a945c4 vs 7336329 (`git clone` into scratch and check out there). Scenarios: 10k tracked, 100k untracked, ignored 19999/20001/200k, 1-3 submodule levels. New costs to isolate: `git config --list` with a large config, `lexists` per before-listed ignored path when only after overflows, `_check_shape` on a 20k-entry snapshot, the extra `open`+`fstat` per file in `_fingerprint`. Flag >10%. (2) Run the suite 3 times for a wall-time spread against 64s. (3) Cost only matters if a real run would feel it (threat model: LFS and huge loose-object cost are out of scope). |
| trudy | armed | Surface present: `target_snapshot.py` runs git over an untrusted repo, reads its files and parses JSON. Scratch only, `timeout` on every call, real subprocesses. (1) Program execution: marker-file probes for `filter.*.clean/process` (non-UTF-8 and odd names, submodule-only), `core.fsmonitor`, `core.hooksPath`, `diff.external`, `textconv`, `gpg.*program`. (2) 00059 exemption: plant a file, symlink and directory named `.git/sharedindex.<x>` between snapshot and compare and record what goes unreported; the threat model puts accidental writes in scope. (3) Corrupted or hand-edited `before.json` must never read `unchanged`: emptied maps and lists, dropped submodules, `ignored_overflow` set on a non-overflow snapshot (does it hide single-file deletions?), deep nesting -> exit 2, never 1. (4) 300 s timeout and fifo handling: rely on the existing suite tests; new fifo probes are blocked here (`mkfifo`). Allocator races are out of scope. Gated at dispatch by `Authorization:` or `--authorized`, not by this row. |

## Mocking strategy

The code calls no external service, so the probes above need no mock. Not reachable or not run:
- `/run-agoge` needs a live Claude Code session and subagent dispatch. Do not simulate it. Report full-pipeline claims `unverified`.
- `dev/bin/release` pulls, tags and pushes. Do not run it. Claims about it are `unverified`.
- CI on HEAD: no run exists, and lanes must not push or dispatch one. Claims about ubuntu behaviour at HEAD are `unverified`.
- Older Python: `uv run --python <v>` in scratch, report `mocked`.
- APFS rejects non-UTF-8 file names and refnames. Emulate only with git objects and refs built in a scratch repo, report `mocked`.
- Files owned by another user need root. Use mode 000 as the stand-in, report `mocked`.
- Missing git: a scratch `PATH` without it, report `mocked`.
- `fsmonitor`: a scratch hook script instead of a watchman daemon, report `mocked`.
- The 300 s git timeout: waiting it out is possible only with a blocking git call; where that needs `mkfifo`, rely on the suite test (which lowers the timeout) and report a lane's own claim `unverified`.

## Authoring assignments

- Surface: the `skills/run-agoge/scripts/` helpers. Runner: pytest via `uv run --directory skills/run-agoge/scripts --with pytest python -m pytest -q -rs`. Run `uv run --with ruff ruff format skills/run-agoge/scripts` and `ruff check` first. Snapshot tests go by topic: `test_target_snapshot_compare.py` (violation kinds, `--allow`), `_fingerprint.py` (fingerprinting, `_load` validation), `_gitdir_limits.py` (git dir, caps, sampling), `_repo_state.py` (refs, ignored, submodules, worktrees), `_programs.py` (target-configured programs). Allocator tests go in `test_allocate_prd_number.py`.
- Worth a regression test: any verified in-scope defect, in particular `--allow` forms that are accepted but match nothing, the `sharedindex.` exemption (both too wide at the root and too narrow below it), and a crafted snapshot that reads `unchanged`.
- Doc-contract defects (CHANGELOG or docstring vs behaviour) go in the hygiene suites (`test_scratch_contract.py`, `test_agoge_registry.py`, `test_run_integrity.py`, `test_prd_emission_contract.py`).
- No specialist executes this. The master authors on a branch after the lanes report.

## Pins and vetoes

Authorization: this project is the operator's own or explicitly authorized.

## Freshness stamp

Last recon: 2026-12-23
Target HEAD: 2a945c4a965184bd698e5cfbd14c7993954554ec
