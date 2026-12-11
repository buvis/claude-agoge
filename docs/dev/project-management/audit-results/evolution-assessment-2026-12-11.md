# Evolution assessment - claude-agoge - 2026-12-11

Scope: quick inline pass (git history, backlog, capsule, tracked tree). No parallel auditors ran; lenses 2, 3, 4, 5 do not apply (no concurrency, transport, API or downstream consumer in this repo). Lens 6 ponytail harvest was not completed (`rg` timed out) and is UNVERIFIED.

## Goal (from README)

Run the product instead of reading the diff: seven specialists (recon, journeys, integration, UX, release truth, performance, security) with one rule, a lane that did not run is never a pass.

## Lens 9 - goal coverage

| capability | status |
|---|---|
| recon plus armed/unarmed cost gate | shipped (agents/olivia.md, SKILL.md) |
| six specialist lanes | shipped (agents/*.md) |
| finding status contract, master audit of evidence | shipped (references/finding-contract.md) |
| target left as found (snapshot/compare) | shipped, over-invested (see F1) |
| security authorization gate | shipped (test_agoge_authorization_gate.py) |
| report, JSON sidecar, PRD emission | shipped (test_sidecar_contract.py, test_prd_emission_contract.py) |
| proof that the specialist prompts find real defects | missing: only the contract plumbing has tests; no fixture target with seeded bugs. UNVERIFIED beyond file listing |

Verdict: the plan, if executed, serves the goal. Backlog 00048-00065 serves only one supporting capability.

## Findings

### F1 - High - lenses 1, 7 - the snapshot guard absorbs most of the project's effort (NEW framing; individual PRDs tracked)
- Of 436 commits in 12 months, 219 touch snapshot, gitdir, fingerprint or run-agoge paths. Of the `fix`/`feat` commits, only 10 fall outside agoge-named scopes.
- `skills/run-agoge/scripts/target_snapshot.py` is 772 lines (largest source file). Its tests total about 4000 lines in 8 files.
- All 18 backlog PRDs (00048-00065) are further snapshot edge cases: non-UTF-8 filter, malformed nested field, FIFO race, LFS store, worktree state, split index, symlinked parent.
- Why it blocks growth: each fix reveals the next exotic repo state. This is a detection arms race against hostile repo layouts, for a check whose job is catching accidental specialist writes (the two-layer defence in the capsule).
- Cheapest direction: write a threat model that states which target states the snapshot must detect. Fail closed with exit 2 on anything outside it (already the contract). Then triage 00048-00065 against that line and hold those outside it.
- Evidence: `git log --since=12.months --format=%s`, `wc -l`, backlog listing.

### F2 - Med - lens 6 - duplicate tracked autopilot state (NEW)
- `docs/dev/project-management/autopilot/{loop-metrics,dispatch-metrics}.jsonl` are byte-identical to `autopilot/ledger/` copies (checked with `cmp`, both pairs).
- Two writers or a migration left both. Drift is certain once one stops being written.
- Direction: find which path the autopilot plugin writes, delete the other with `git rm`.

### F3 - Low - lens 1 - stale project capsule (NEW)
- `meta/project-capsule.md` is dated 2026-11-25. Its Component Boundaries list only two scripts and omit the 8 snapshot test files, `snapshot_fixtures.py` and `conftest.py`. It does not mention the 20000-file ignored cap or sampled fingerprints.
- Direction: refresh the capsule after F1 triage.

### F4 - Low - agent memory stale (NEW)
- Memory `formatter-churn-after-edits` says the repo has no formatter config. AGENTS.md now mandates ruff format. Update or delete the memory.

### F5 - Med - lens 9 - no seeded-bug check of the specialists (NEW, UNVERIFIED)
- The test suite covers the master's scripts and contracts. No fixture product with known defects shows that walter, heidi, judy, wendy, peggy or trudy find them. The headline claim ("runs your product") is untested end to end.
- Direction: one PRD for a tiny fixture app with 3-5 seeded defects and a manual-run acceptance recorded under audit-results. It is an attended run, since lanes need a live model.

## What the architecture gets right

- Contracts live in prompts and are injected verbatim. Agent files stay path-free.
- Exit contract is clean: any unexpected error maps to 2, never 1.
- Cost gate (unarmed lanes never run) and human-owned `Pins and vetoes` section.
- Scripts are stdlib-only with `git` as the single dependency.

## Checked and safe

- Source size outside target_snapshot.py is small (next largest non-test file is `allocate_prd_number.py`).
- Backlog numbering: lowest-first matches the order the PRDs were written, and ground_prd resolved 430 of 514 tokens (66 declared-new, 18 unresolved, mostly env/stdlib names).

## Roadmap (ordering authority)

| phase | item | action |
|---|---|---|
| P1 | F1 triage | Write a short threat-model note for the snapshot, then review 00048-00065 against it. Hold PRDs outside the line. Needs the owner's call on scope. |
| P1 | F2 | `git rm` the unused duplicate metrics path. |
| P2 | F5 | New PRD: seeded-defect fixture and attended run. Number after the surviving backlog items. |
| hygiene | F3, F4 | Refresh capsule after P1. Fix the memory entry. |

No PRDs were created. F1 triage changes what the backlog means and the owner decides it.
