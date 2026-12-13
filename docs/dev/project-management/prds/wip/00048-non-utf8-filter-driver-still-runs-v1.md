---
design: skip
default_model: opus
model_tier_rationale: byte-level contract between git config output, surrogate-escaped names and the GIT_CONFIG_KEY environment
---
# A filter driver whose name holds invalid UTF-8 bytes still runs during snapshot and compare

Source: agoge run 2026-11-25, finding 1 of 18 (HIGH, verified, lane trudy), `docs/dev/project-management/audit-results/agoge-2026-11-25.md`. Decision: accepted, option 1 (discover on bytes).

## Problem

`target_snapshot.py` promises never to run the target repo's filter programs. `_own_filter_overrides` finds the drivers with `git config --get-regexp '^filter\..*\.(clean|process|required)$'`. In a UTF-8 locale, git's regex does not match a key whose driver name holds an invalid UTF-8 byte (`filter.x\377y.clean`), so that driver gets no override and git runs it during `snapshot` and `compare`. Under `LC_ALL=C` the same regex matches and the driver is disabled.

A hostile target repo can make every agoge integrity check run a program of its choice. This is the attack path the 0.3.1 fix closed, and the 0.3.1 CHANGELOG claim ("no longer runs the repo's fsmonitor, clean or process filter programs") is false for such names.

## Solution

Discover filter drivers without a git regex. `_own_filter_overrides` runs `git config --includes --null --name-only --list` (same `_run_git` call, same `_STATIC_OVERRIDES`, `allow_fail=True`). Exit 0 is success; any other exit raises `Fail("git config filter discovery failed: <first stderr line or 'exit N'>")`, as today. Split stdout on NUL, decode each name with `os.fsdecode` (surrogateescape), and keep the names that match the Python pattern `_FILTER_KEY_REGEX` (`^filter\..*\.(clean|process|required)$`). Strip the `filter.` prefix and the final `.<prop>` with `rsplit(".", 1)` as today. The driver names stay surrogate-escaped `str` all the way to `GIT_CONFIG_KEY_<n>`, where `subprocess` encodes them back to the original bytes.

Update the `_own_filter_overrides` docstring: discovery is one unscoped `git config --list`, matched in Python, so no locale can hide a key from it.

## Requirements

### Must have
- With `LANG=en_US.UTF-8` and `LC_ALL=en_US.UTF-8`, a clean filter named `x\xff<tag>` (required, mapped to `*.txt`, with a same-size edit pending) does not run during `snapshot` or `compare`.
- Every existing test in `test_target_snapshot_programs.py` still passes.
- `CHANGELOG.md` `[Unreleased]` `### Fixed`: `- **run-agoge**: target snapshot and compare no longer run a repo's filter driver whose name holds bytes that are not valid UTF-8`.

### Nice to have
- None.

## Implementation

### Module: filter discovery
- **Location**: `skills/run-agoge/scripts/target_snapshot.py`, `skills/run-agoge/scripts/test_target_snapshot_programs.py`, `CHANGELOG.md`
- **Responsibility**: find every filter driver the repo declares, whatever bytes its name holds.
- **Exports**: none
- New symbols: `test_snapshot_does_not_run_clean_filter_with_non_utf8_name`
- **Risk**: `git config --list` output grows with the whole config, not only filter keys (small). A driver name with odd bytes must survive `GIT_CONFIG_KEY_<n>`; the test proves it on macOS, Linux CI is unverified until the first push.

### Dependencies
- filter discovery: No dependencies (foundation). Land this before PRD 00051, which sets `LC_ALL=C` for every git call and would turn this PRD's red test green on its own.

## Test Strategy

The test mints the name at run time (`_driver()` principle), writes `.gitattributes` as bytes, passes the key to `git config` as `os.fsdecode(b"filter.x\xff" + tag + b".clean")`, and keeps the positive control `_assert_program_ran` so an inert fixture cannot pass. Evidence from the run:

```
The probe configured filter.x\377y.clean (pointing at a marker script) with required=true
and attributed *.txt to it. After a same-size edit, `target_snapshot.py snapshot` returned
rc=0 and the marker read `ran filter`. `compare` did the same. Under LC_ALL=C the marker
stayed `none`. `_filter_overrides()` returned only `filter.lfs.*`. Controls `Ev.il`, `A=B`
and `UPPER` were all blocked.
```

## Tasks

### Phase 0: Fix
- [ ] Add `test_snapshot_does_not_run_clean_filter_with_non_utf8_name` in `skills/run-agoge/scripts/test_target_snapshot_programs.py`: copy `template_target`; set `LANG` and `LC_ALL` to `en_US.UTF-8` in the fixture env; driver name is the bytes `b"x\xff"` plus a random hex tag; write `.gitattributes` as bytes `*.txt filter=<driver>` and commit it; set `filter.<driver>.clean` to the `_marker` script and `filter.<driver>.required` to `true` (keys passed through `os.fsdecode`); make a same-size edit to `notes.txt`; call `_assert_program_ran`; then `_snap` and `_compare` must leave no marker log, and `_compare` exits 0 - Acceptance: `pytest -k non_utf8_name` fails on the unmodified script.
- [ ] In `_own_filter_overrides`, replace the `--get-regexp` call with `git config --includes --null --name-only --list` and select names in Python with `_FILTER_KEY_REGEX` after `os.fsdecode`; exit 0 is success, any other exit raises the existing `git config filter discovery failed: <detail>` failure; update its docstring (depends on: previous task) - Acceptance: `pytest -k non_utf8_name` passes and `pytest skills/run-agoge/scripts/test_target_snapshot_programs.py` passes.
- [ ] Add the `CHANGELOG.md` entry under `[Unreleased]` `### Fixed`: `- **run-agoge**: target snapshot and compare no longer run a repo's filter driver whose name holds bytes that are not valid UTF-8` - Acceptance: `rg -F "filter driver whose name holds bytes that are not valid UTF-8" CHANGELOG.md` hits.

## Success Criteria

- `pytest -k non_utf8_name` passes; the full suite passes under `dev/bin/release-checks`.
