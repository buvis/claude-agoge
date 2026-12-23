---
design: skip
model_tier_rationale: docs-only, one appended section and two file moves; no default_model floor is needed
---
# Close the snapshot test speed goal with the measured evidence

Source: agoge run 2026-11-29, finding 4 of 16 (MEDIUM, verified, lane peggy), `docs/dev/project-management/audit-results/agoge-2026-11-29.md`. Decision: accepted 2026-12-11, option 2 (close PRD 00041 and its triage stub 00045 with the evidence). PRD 00041's own Must have allows this: "If the profile shows that 25% is not reachable without a loss of isolation, stop after the profile task, record the numbers, and close this PRD with that evidence."

## Problem

PRD 00041 (on hold) asks for a suite wall time at least 25% lower. Commit 9316475 moved the snapshot tests to run the script in-process. Peggy counted the work: it removed 266 Python process starts and left all 4,677 git process starts in place. The most that saves is about 8 s, 11-13% of the suite, and the 25% goal needs a loss of test isolation or a large restructuring of the tests that nobody asked for. The hold stub 00045 tracks the same missed target. Both sit open with no path to done.

## Solution

Append a `## Closing evidence` section to PRD 00041 with the measured numbers, then move 00041 and 00045 from `docs/dev/project-management/prds/hold/` to `docs/dev/project-management/prds/done/` with `git mv`. No code changes.

## Requirements

### Must have
- 00041 has a `## Closing evidence` section holding the evidence block below and the sentence "Closed without meeting the 25% goal: the remaining cost is git process starts, and cutting them needs shared fixtures that lose test isolation."
- 00041 and 00045 are under `docs/dev/project-management/prds/done/` and no longer under `hold/`.

### Nice to have
- None.

## Implementation

### Module: PRD housekeeping
- **Location**: `docs/dev/project-management/prds/hold/00041-snapshot-tests-still-take-55-seconds-v1.md`, `docs/dev/project-management/prds/hold/00045-triage-r1-the-prd-must-have-of-at-least-25-lowe-v1.md`
- **Responsibility**: record why the goal closes and file both PRDs as done.
- **Exports**: none
- **Risk**: none. The change is a move and one appended section.

### Dependencies
- PRD housekeeping: No dependencies (foundation)

## Test Strategy

Docs only, no test. The closing evidence, verbatim from the run:

```
A pytest plugin plus a `git` shim on PATH counted python 292 -> 26 and git execs 4677 -> 4677
(a6d6767 -> 9316475), and 4687 at HEAD. Median unit costs, each measured twice: 30.5 / 30.1 ms per
Python start and 8.7 / 8.2 ms per git exec. Saving is at most 266 x 30 ms, about 8 s, or 11-13% of
the suite. Git execs cost at least 38 s. Wall times (HEAD 74.8 / 65.7 / 75.3 s, a6d6767
66.2 / 76.8 / 67.1 s) are too noisy to show a difference either way.
```

## Tasks

### Phase 0: Close
- [ ] Append `## Closing evidence` to `docs/dev/project-management/prds/hold/00041-snapshot-tests-still-take-55-seconds-v1.md` with the evidence block from the Test Strategy and the sentence from Requirements. Premise: 00041 and 00045 are both still under `docs/dev/project-management/prds/hold/`; if either is not, skip both tasks and report - Acceptance: `rg -F "Closed without meeting the 25% goal" docs/dev/project-management/prds/hold/00041-snapshot-tests-still-take-55-seconds-v1.md` hits.
- [ ] `git mv` 00041 and 00045 from `prds/hold/` to `prds/done/` (depends on: previous task) - Acceptance: `ls docs/dev/project-management/prds/done/00041-snapshot-tests-still-take-55-seconds-v1.md docs/dev/project-management/prds/done/00045-triage-r1-the-prd-must-have-of-at-least-25-lowe-v1.md` lists both files and neither is under `prds/hold/`.

## Success Criteria

- PRDs 00041 and 00045 are in `prds/done/`, and 00041 carries the measured evidence.
