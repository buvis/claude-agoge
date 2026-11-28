# Rework design: 00041-snapshot-tests-still-take-55-seconds-v1 (cycle 1)

Source review: docs/dev/project-management/reviews/00041-snapshot-tests-still-take-55-seconds-v1-review-1.md (head_sha b3c4f3140ffeb4c7843a67462fc472064ad835ac)

The 🔴 CRITICAL row this design closes (R1, consensus 2/4, Alice and Blake):

> The PRD's must-have of at least 25% lower wall time is not met on a
> like-for-like rerun, and the commit's "33%" claim rests on a baseline neither
> reviewer could reproduce. The commit message compares 73-74 s against a
> "110.58 s baseline", but the PRD's Problem section puts the baseline at 55 s.
> Alice ran the pre-change tree (3801ea5) and HEAD back to back on this machine:
> pre-change 81.71 s and 75.50 s, HEAD 70.06 s and 62.15 s, a cut of about
> 14-18%, with 300 passed and 2 skipped in every run. Blake's narrow per-file
> runs show 6-9%. The PRD says that if 25% is not reachable, the build must stop
> after the profile task and close the PRD with the evidence. Either find a
> larger cost (the git subprocesses inside target_snapshot.py are still
> untouched) or record these numbers and close.

## Architecture fit

Prior fix: none - there was no prior rework fix.

The work range `3801ea5..b3c4f31` touches one product file,
`skills/run-agoge/scripts/snapshot_fixtures.py` (+57 lines), plus autopilot
ledger files and the PRD itself. It added `_InProcessResult`, `_run_subprocess`,
`_run_inprocess` and the `timeout`-based router in `_run`, removing the
python-interpreter start from every snapshot CLI call that does not need a real
process boundary. Nothing in `target_snapshot.py` changed, so every git
subprocess the script spawns per call is still spawned.

The two defects R1 names are in different layers:

1. **Evidence layer.** The claim of a 33% cut compares a 110.58 s number that
   neither reviewer could reproduce against a 73-74 s number. Two independent
   same-machine A/B measurements put the real cut at 6-18%. The PRD's must-have
   is "at least 25% lower, on the same machine", so the claim as recorded does
   not establish the requirement. This was introduced by the prior fix's commit
   message, not merely exposed by it.
2. **Cost layer.** The profile attributed a single `select.poll` wait to the
   python start, although that wait also covers the git children each snapshot
   run spawns. The largest remaining cost therefore stayed untouched. This was
   exposed by the prior fix, not introduced by it: the misattribution is in the
   T1 profile, which predates the change.

The layer boundary matters because the fix order is forced. The measurement must
be corrected first, since a correct measurement is the only thing that can decide
whether the PRD's 25% target is still reachable or whether its own escape clause
applies: "If the profile shows that 25% is not reachable without a loss of
isolation, stop after the profile task, record the numbers, and close this PRD
with that evidence."

## Module placement

Edits to existing files only. No new files.

- `skills/run-agoge/scripts/target_snapshot.py` - edit `take_snapshot` to stop
  running one identical git command twice per snapshot.
- The PRD `docs/dev/project-management/prds/wip/00041-snapshot-tests-still-take-55-seconds-v1.md` -
  no edit by this design. The rework task records its numbers in its commit
  message, exactly as the PRD's first must-have requires.
- No change to `snapshot_fixtures.py`'s in-process runner. It is sound: Blake
  verified cwd, `os.environ` and both module caches are saved and restored in a
  `try/finally`, and the pass and skip counts match at 300 passed, 2 skipped.
  The single-voice de-slop notes about it (R7, R8, R11) were discarded at the
  decision gate and are not in scope here, and interface 4 step C's authorized
  edit set excludes them explicitly.
- `skills/run-agoge/scripts/test_target_snapshot*.py` - edits only if interface
  4 step C selects alternative D (read-only snapshot reuse within a single
  test), which changes call sites inside individual tests and adds, deletes and
  weakens nothing. Not touched otherwise.

## Interfaces & contracts

### 1. `target_snapshot.take_snapshot` runs `ls-files --stage -z` once per repo

Closes: R1, the cost half - "find a larger cost (the git subprocesses inside
target_snapshot.py are still untouched)".

**Full census of identical `ls-files --stage -z` calls per repo.** Three call
sites run that exact command on the same repo, and two of them walk the
submodules identically:

- `skills/run-agoge/scripts/target_snapshot.py:265` - inside
  `_filter_overrides`:
  `_run_git(repo, ("ls-files", "--stage", "-z"), _STATIC_OVERRIDES, False)`,
  read at `:266-270` to find `160000 ` entries and recurse into each submodule.
- `skills/run-agoge/scripts/target_snapshot.py:431` - inside `take_snapshot`:
  `_git(repo, "ls-files", "--stage", "-z")`, read to find `160000 ` submodule
  entries and recurse into each at `:435`.
- `skills/run-agoge/scripts/target_snapshot.py:467` - inside `take_snapshot`:
  `_sha(_git(repo, "ls-files", "--stage", "-z").stdout)`, the `index` field.

So a snapshot of a repo with submodules spawns that command three times per
repo and walks the submodule list twice. This is the PRD's own named example:
"drop git calls that give the same answer twice".

**This interface dedupes the `:431`/`:467` pair only.** Those two are provably
interchangeable: both go through `_git`, both pass the same `repo` and the same
argument tuple, and `_git` at `:279` adds
`_STATIC_OVERRIDES + _filter_overrides(repo)` to both, with
`_filter_overrides` memoised per `os.path.realpath(repo)` in
`_filter_override_cache`, so the environment of the two processes is identical
byte for byte.

**The `:265` call is deliberately NOT deduped here, and the reason is
recorded.** Merging it would mean either (a) passing index bytes down into
`_filter_overrides`, which is called before any filter override is known and is
the function that *produces* the override environment - so it would have to read
the index under `_STATIC_OVERRIDES` while `take_snapshot` reads it under the
full override set, and claiming the two are equivalent rests on an untested
assertion that filter overrides cannot affect `ls-files --stage` output; or (b)
adding a third module-level cache for index bytes beside
`_filter_override_cache`, which would have to be invalidated on every repo
mutation inside one process. The `compare` verb snapshots a repo that tests
mutate between calls, so a stale index cache is a correctness risk, not a
performance detail. The cost of the `:265` call is therefore measured by
interface 3 and carried into interface 4's decision as a named remaining
candidate; it is not removed by guesswork in this cycle.

The contract:

- Bind the result once, before the submodule loop, to a local named
  `index_stage`:
  `index_stage = _git(repo, "ls-files", "--stage", "-z").stdout`
- The submodule loop iterates `index_stage.split(b"\0")` instead of calling
  `_git` again.
- The `"index"` key becomes `_sha(index_stage)`.
- Signature unchanged: `def take_snapshot(repo: str) -> dict`.
- The returned dict keeps every key, in the same order, with byte-identical
  values. `_sha` receives the same bytes it receives today, so the `index` sha
  does not change and existing snapshot JSON stays comparable.
- No other `_git` call in `take_snapshot` is removed, merged or reordered. The
  two `ls-files -o -i --exclude-standard` calls in the `for extra in ([],
  ["--directory"])` loop pass different arguments and are not duplicates.

**The index observation point moves earlier, and that is a contract, not an
accident.** Today the `index` sha is read at `:467`, after the submodule
recursion at `:435` and after the `worktree list`, `ls-files --others` and
`ls-files -o -i` calls. After the dedup it is read at the `:431` position,
before all of them. Two consequences, both stated rather than papered over:

- **Output.** For a repo that does not change during the snapshot the bytes are
  identical, so the `index` sha and every `compare` verdict are unchanged. For a
  repo whose index is written *during* the snapshot, today's output can encode
  two different index states (one in `submodules`, one in `index`) while the new
  output encodes one. The new behaviour is the defensible one - a snapshot
  should describe a single moment - and `compare` reads `index` as an opaque sha
  (`target_snapshot.py:1147`, `if before["index"] != after["index"]`), so no
  comparison logic depends on which moment it came from. The contract is
  therefore: **the snapshot observes the index once, at the start of the
  `take_snapshot` body, before the submodule recursion.**
- **Failure timing.** `_git` raises `Fail` on a non-zero exit, so a repo whose
  index becomes unreadable mid-snapshot exits 2 today at `:467` and after the
  change exits 2 at the earlier point. The exit code and the single
  `target_snapshot: <reason>` stderr line are the same; only the position in the
  call sequence differs, and no test asserts on which git call failed.

The task must confirm both claims empirically before committing, via the
equivalence checks in `## Test strategy outline`, and must state the
observation-point change in the commit message. If either check fails, interface
1 is withdrawn and interface 4 step B treats the dedup as a candidate with a
non-`none` isolation cost.

### 2. The rework commit records a reproducible same-machine A/B measurement

Closes: R1, the evidence half - "the commit's 33% claim rests on a baseline
neither reviewer could reproduce".

The rework commit message must carry, as plain numbers:

- The command, verbatim: `dev/bin/release-checks`.
- Three runs of the pre-change tree at `3801ea51c40fb567e1306e9a4f0c6df454932b9e`
  and three runs of the reworked tree, **alternated** (base, head, base, head,
  base, head) rather than grouped, so a drifting machine load cannot land
  entirely on one side.
- The **median** of each set of three, and the percentage cut computed from the
  two medians. The median, not the minimum and not the mean: one outlier under
  load is what produced the unreproducible 110.58 s figure.
- The pass and skip counts of every one of the six runs. All six must read
  300 passed, 0 failed, 2 skipped. Any other count fails the PRD's "the same
  tests run" must-have and stops the task.
- The `--durations=15` table of the final head run, as the PRD requires.
- A one-line statement of the machine state during the runs (whether other
  autopilot sessions or builds were running).

The 110.58 s number is not re-used, re-cited or defended. It is superseded.

### 3. The profile splits python-start cost from git-subprocess cost

Closes: R1's instruction to find the larger cost before claiming the target is
unreachable.

Before concluding anything about reachability, the task must attribute the
`select.poll` wait rather than assume it. One profiled slow test, with the costs
reported separately:

A single snapshot's git time cannot by itself establish what a candidate saves
across the suite, so the measurement has two halves: per-call-site cost, and
how often each site runs.

**Half one - per-call-site cost, one profiled slow test.**

- A **per-call-site git census**, keyed by `(call site, argument tuple)`, not by
  argument tuple alone: the three identical `ls-files --stage -z` calls must
  appear as three separate rows (`_filter_overrides:265`, `take_snapshot:431`,
  `take_snapshot:467`), because interface 4 has to cost them independently.
  `_run_git` at `skills/run-agoge/scripts/target_snapshot.py:199` is the single
  choke point for every git call the script makes (`_git` at `:279` and
  `_filter_overrides` at `:238` and `:265` are its only callers), so
  instrumenting that one function plus the caller's line number is sufficient
  for this half.
- Each row also records whether the call was served from
  `_filter_override_cache` or spawned a process, since a cached call costs
  nothing and must not be credited as a saving.
- **Git calls made by fixture setup**, which `_run_git` does not see: the
  helpers in `skills/run-agoge/scripts/snapshot_fixtures.py` call `_git` at
  `:46` for repo construction and `_add_submodule` at `:191` for submodules.
  These are measured separately, because a candidate inside
  `target_snapshot.py` cannot save fixture time.
- **Fixture copying** (`_copy_target` at
  `skills/run-agoge/scripts/snapshot_fixtures.py:76`), **python-interpreter
  start** and **import time**, each reported as its own number. The python start
  is zero per call on the in-process path and non-zero on the subprocess path,
  so the subprocess tests are timed separately from the in-process ones.

**Half two - call frequency across the suite.** Count how many times each
call site runs during a full `dev/bin/release-checks`, from the same
instrumentation. A candidate's suite-wide saving is its per-call cost times its
suite-wide count, and nothing is extrapolated silently: any figure derived
rather than measured is labelled as an estimate with its basis.

**Profiling comes before editing.** Both halves are measured on the unmodified
tree before interface 1's dedup is written, so the census is a property of the
code as it stands, not of the code after a change.

**The instrumentation is not committed.** It is a local patch or a scratch
script applied for the measurement run and reverted; the committed diff of this
rework contains interface 1's dedup and nothing else.

`## Module placement` lists `target_snapshot.py` as edited for the dedup only.

The commit message states these numbers. This is what makes any later claim
about reachability evidence rather than a guess.

### 4. The exit rule: 25% or the PRD's own escape clause

Closes: R1's "Either find a larger cost ... or record these numbers and close".

The PRD's escape clause fires only "if the profile shows that 25% is not
reachable **without a loss of isolation**". That precondition is a measurement,
not an assertion, so the branch below may not be taken on a sentence of prose.
The procedure, in order, after interface 1 is in and interface 2's measurement
is run:

**Step A.** If the median cut is at or above 25%, the must-have is met. Record
the numbers and finish. Stop here.

**Step B - build the candidate table.** From interface 3's per-call-site census
and its suite-wide call counts, one row per remaining removable cost, every cell
filled from measurement rather than judgement:

| cell | content |
|---|---|
| candidate | the call site or change |
| measured cost | per-call cost times suite-wide call count, from the census |
| overlaps | the other candidates whose saving this one would partly consume |
| isolation cost | the specific isolation property its removal breaks, or `none` |
| in authorized set | yes or no, per the set defined in step C |

The `overlaps` cell exists because raw git time double-counts: removing the
`:265` call also removes its submodule walk, which overlaps the `:431` walk, so
their savings may not be added. Candidates that overlap are costed **jointly**,
as a combined row, not summed naively.

The candidates that must appear, because they are already known:

- The third `ls-files --stage -z` and the duplicated submodule walk in
  `_filter_overrides` (`skills/run-agoge/scripts/target_snapshot.py:265`), per
  interface 1's declined-with-reason entry. Its isolation cost is the stale
  index-cache risk interface 1 names, under the `compare` verb; if the census
  shows the cost is large, the cheaper plumbing option (a) must be re-examined
  and its equivalence tested rather than asserted.
- Alternative D, read-only snapshot reuse **within a single test**, which is the
  PRD's own isolation-preserving example (`## Alternatives considered`).
- Alternative C, a shared read-only snapshot across tests, with the isolation
  cost `## Alternatives considered` records.
- Any further row the census itself reveals.

The `_filter_override_cache` clearing in `snapshot_fixtures._run_inprocess`
appears in the table as a measured row **but is marked `in authorized set: no`**:
it lives in `snapshot_fixtures.py`, which `## Module placement` excludes and
whose single-voice findings the decision gate discarded. It is costed so the
evidence is complete, and recorded as a follow-up rather than cut here.

**Step C - the authorized edit set, and iteration.** The only edits this cycle
may make are:

1. interface 1's dedup inside `target_snapshot.take_snapshot`;
2. one further edit inside `skills/run-agoge/scripts/target_snapshot.py`, chosen
   from the step B rows marked `in authorized set: yes`;
3. alternative D, reuse within a single test, if the table shows it carries the
   largest isolation-neutral saving.

Nothing in `snapshot_fixtures.py`'s in-process runner, and nothing the decision
gate discarded, is in that set. A candidate outside it is recorded as a
follow-up, never cut here.

Iteration: while the gap to 25% is open and the table still holds a jointly
costed group of `isolation cost: none`, `in authorized set: yes` candidates whose
**combined** measured saving could close it, cut that group and re-measure per
interface 2, recomputing the gap from the new medians each time. At most **two**
such iterations in this cycle. Reaching 25% finishes as in step A.

**Step D - the escape clause, or an unresolved outcome.** Two distinct endings,
and conflating them is what the prior cycle did:

- **Escape clause** (closes the PRD): every remaining candidate either carries a
  named, non-`none` isolation cost, or the jointly costed isolation-neutral
  group demonstrably cannot close the gap. This is the PRD's own condition, "not
  reachable without a loss of isolation", established by the table. The commit
  message records the six timings and two medians from interface 2, the full
  per-call-site census and call counts from interface 3, and the complete step B
  table. The PRD then closes on that evidence, as its Success Criteria permit:
  "or the PRD is closed with the profile that shows why not".
- **Unresolved** (does NOT close the PRD): the iteration cap in step C was
  reached while an isolation-neutral group that could still close the gap
  remained, or the timings were too noisy to decide. The task records the same
  evidence and reports the outcome as unresolved, naming the untried candidate.
  Hitting a cycle cap is not proof that the target needs a loss of isolation,
  and must never be written up as the escape clause.

**Noise policy.** A set of three runs whose spread (max minus min) exceeds 10%
of its median is discarded and re-run once, with the machine state recorded. If
the second set is also that noisy, the outcome is **unresolved**, not the escape
clause: a noisy measurement cannot establish unreachability.

**What is forbidden at every step.** Weakening, skipping or deleting a test to
reach the number. Reporting a percentage the six runs do not support. Taking the
escape clause without the step B table. Editing anything outside step C's
authorized set. Summing overlapping candidates' savings.

Step A, step C's success exit, and both step D endings all close R1: each one
reports what the measurement actually shows. What R1 forbids is the third thing
the prior cycle did: reporting a number the measurement does not support.

## Data flow

Unchanged in shape. One `git ls-files --stage -z` process per snapshotted repo
instead of two; its stdout bytes now flow to two consumers in the same function
(the submodule scan and the `index` sha) instead of one each. Because
`take_snapshot` recurses into every submodule at
`skills/run-agoge/scripts/target_snapshot.py:435`, the saving is one git process
per repo in the snapshot tree, not one per snapshot call.

Snapshot JSON output, exit codes, stdout and stderr are byte-identical before
and after **for a repo that is quiescent during the snapshot**, which is every
case the test suite and every real `run-agoge` lane exercise. For a repo whose
index is written mid-snapshot, the single observation point replaces today's two,
per the index-observation-point contract in `## Interfaces & contracts` entry 1;
that is the one behavioural difference this rework carries, and it is stated
there and in the commit message rather than claimed away here. The `compare`
verb reads the same fields either way and treats `index` as an opaque sha.

## Reuse inventory

- `_git(repo, *args, allow_fail=False)` at
  `skills/run-agoge/scripts/target_snapshot.py:276` - the existing single
  wrapper for every git call. Interface 1 reuses it and simply calls it once
  instead of twice; no new helper is introduced.
- `_run_git` at `skills/run-agoge/scripts/target_snapshot.py:199` - the single
  `subprocess.run` choke point. Interface 3 instruments this one function rather
  than adding timing to call sites.
- `_sha` at `skills/run-agoge/scripts/target_snapshot.py:57` (per the computed
  mechanical-facts block) - already used for the `index` field. Reused
  unchanged; it receives the same bytes.
- `_filter_override_cache` at `skills/run-agoge/scripts/target_snapshot.py:133`
  and the `functools.lru_cache` on `_is_symlink_escaping` at
  `skills/run-agoge/scripts/target_snapshot.py:290` - the module's existing
  memoisation. Greps run: `rg -n "lru_cache|functools|cache"
  skills/run-agoge/scripts/target_snapshot.py`. No general-purpose git-result
  cache exists, and interface 1 deliberately does not add one: a local variable
  inside one function is the smaller change and carries no cross-call staleness
  risk.
- A timing or benchmark helper: nothing found. Greps tried:
  `rg -n "durations|perf_counter|benchmark|timeit|elapsed" --glob '!docs/**' .`
  which returns one prose line in
  `skills/run-agoge/references/perf-playbook.md:59` and no code. Interface 3
  therefore uses `time.perf_counter` directly in a throwaway local wrapper, not
  a committed helper.
- `~/.claude/rules-library/rationalizations.md` was not readable from this
  session, so the sweep used its own verb/noun synonym sets
  (cache/memoise/store; time/duration/elapsed/benchmark).

## Alternatives considered

**A. Smallest diff: correct the record only.** Change no code. Re-measure
honestly, record the 14-18% in the commit message, and close the PRD under its
escape clause. Good: zero risk to the product, and it closes R1's evidence half
immediately. Bad: it closes the PRD without trying the one cut the PRD names by
hand ("drop git calls that give the same answer twice") and that R1 names as
untried, so the escape clause would be invoked before the cheap option was
tested. Ugly: the next reader cannot tell whether 25% was unreachable or merely
unattempted.

**B. Chosen: dedupe the one proven-duplicate git call, then measure, then apply
the exit rule.** Good: the duplicate at lines 431 and 467 is provable by reading
the two call sites, the fix is a local variable, and the output is byte-identical,
so no test can legitimately change behaviour; it also tests the PRD's own named
example before any escape clause is invoked. Bad: one git process per repo is
probably not 25% on its own, so the escape clause may still be reached - the
extra work buys evidence, not a guaranteed pass. Ugly: it tempts a follow-on
"just a few more git calls" loop; interface 4's exit rule exists precisely to
forbid that.

**C. Share one read-only snapshot across many tests.** The PRD lists this as an
option. Good: potentially the largest saving, since it removes whole snapshot
runs rather than one process each. Bad: it breaks the PRD's own isolation
must-have in the general case - tests that mutate the target cannot share a
snapshot, and deciding which may share is a per-test judgement across three test
files. Ugly: an accidental share makes one test's failure appear in an unrelated
test, which is the class of bug that costs days.

**D. Reuse one read-only snapshot within a single test.** This is the PRD's own
wording ("share read-only snapshots inside one test"), and it is a different
option from C: the sharing never crosses a test boundary, so no test can see
another's state. Several tests call `_snap` and then `_compare` against the same
unmutated target, which snapshots it twice; the second snapshot could reuse the
first where the test does not mutate the target between them. Good: it removes
whole snapshot runs - roughly fifteen git processes each - rather than one
process, so it is the largest isolation-neutral saving available, and the PRD
names it as isolation-preserving. Bad: it is a per-test judgement about whether
the target was mutated between the two calls, across three test files, and a
wrong judgement makes a test silently stop checking what it was written to
check. Ugly: it is invisible when wrong - the test still passes, having compared
a snapshot against itself.

Chosen: **B** for this cycle's committed change, with **D** carried into
interface 4 step B as the measured candidate to cut if B's measurement leaves a
gap and the census shows D's saving is the largest isolation-neutral one. B's
extra size over A is one local variable; D is deliberately gated behind a
measurement rather than attempted on a hunch, because its failure mode is a test
that passes while checking nothing. C stays rejected: its isolation cost is
real and it is not needed while D is available.

## Risks & edge cases

- **The dedup changes `index` or submodule detection.** Guarded by the contract:
  the same bytes reach `_sha` and the same bytes are split for the `160000 `
  scan. The existing 300-test suite compares snapshot JSON throughout, so a
  divergence fails loudly.
- **A git index that changes between the two old calls.** Today's two calls could
  in principle observe different index states; one call cannot. This makes the
  snapshot more internally consistent, not less, and no test depends on the two
  fields disagreeing.
- **The measurement still cannot be reproduced.** Interface 2's alternation and
  median are the mitigation, and the machine-state line makes a loaded run
  visible instead of silent. If the six runs scatter so widely that no median is
  defensible, that itself is recorded and the escape clause applies.
- **Likely next changes after this PRD.** (1) Another pass at the remaining git
  subprocess cost, which interface 3's split profile will have already
  quantified. (2) Moving more tests onto the in-process path as new tests are
  added, which the `timeout` router already handles with no further design. (3)
  A shared read-only snapshot fixture (alternative C), which this design does not
  box in: it touches no fixture code, so C remains open with its isolation
  question intact.
- **Boxed in by this design:** nothing in `snapshot_fixtures.py`, since this
  design does not edit it.

## Test strategy outline

- No new test, no deleted test, no skipped or weakened test. The must-have is
  that pass and skip counts stay at 300 passed, 0 failed, 2 skipped.
- The existing suite is the regression check for interface 1: every snapshot
  test compares snapshot JSON that carries the `index` sha and the `submodules`
  map, so a wrong dedup fails many tests at once rather than none.
- Submodule coverage specifically: the tests that build a submodule through
  `_add_submodule` exercise the `160000 ` branch that now reads the bound bytes,
  so the recursion path is covered by existing tests.
- **No fail-first test applies to interface 1, because the change is
  behaviour-preserving by construction.** Saying so plainly is the honest
  position; inventing a test that cannot fail is not. Two equivalence checks
  stand in its place, and both CAN fail:
  1. In a scratch run against a fixture repo that has a submodule, call
     `_git(repo, "ls-files", "--stage", "-z")` twice and assert the two stdout
     byte strings are equal. A failure here refutes interface 1's premise.
  2. Snapshot the same fixture repo on the pre-change tree and on the reworked
     tree and assert the two snapshot JSON files are byte-identical. A failure
     here means the dedup changed output.
  Record both results in the commit message. The PRD Test Strategy's
  revert-one-fix check applies to a behaviour change; this rework has none, and
  the prior cycle's commit recorded no such check either, which is itself noted
  in the review file as R10.
- Timing is reported, not asserted. No test gates on wall time; wall time is
  recorded in the commit message per interface 2.

## Review log

dispatch 1 (claude): cardinal-sin 0, blocker 2, non-blocker 3, question 2

Blockers found and fixed in the doc:

- Interface 4's below-25% branch invoked the PRD escape clause on an assertion
  rather than on measured evidence, making the outcome predetermined. Fixed:
  interface 4 is now a four-step procedure (A finish, B candidate table built
  from the census, C cut the largest isolation-neutral candidate and re-measure
  once, D escape clause only when every candidate is too small or carries a
  named isolation cost).
- The duplicate-git census was incomplete: `_filter_overrides`
  (`target_snapshot.py:265`) runs a third identical `ls-files --stage -z` and
  repeats the submodule walk. Verified against the code. Fixed: interface 1 now
  carries the full three-site census, dedupes the provably interchangeable
  `:431`/`:467` pair, and declines the `:265` merge with its reason (the
  override-environment asymmetry and the stale index-cache risk under the
  `compare` verb), carrying its cost into interface 4 step B as a named
  candidate.

Non-blockers (recorded, not fixed unless noted):

- The chosen dedup is about one git process out of roughly fifteen per
  snapshot, so it is expected to be low single digits and cannot on its own
  close the 7-11 point gap to 25%. Its purpose is evidence, not the target.
  Interface 4 steps B-D now carry that consequence.
- Interface 3's instrumentation of `_run_git` read as a product edit while the
  reuse inventory called the timing wrapper throwaway. Fixed anyway (one line):
  interface 3 now states the instrumentation is uncommitted and the committed
  diff carries the dedup only.
- Interface 2 mandates 300 passed / 2 skipped for all six runs, tracing that
  figure only to Alice's prose. Suggested: confirm by `--collect-only -q` on
  both trees before treating a mismatch as a must-have failure.
- The fail-first bullet in `## Test strategy outline` was self-contradictory and
  could not fail as written (the reviewer rated it blocker-adjacent and recorded
  it as a non-blocker). Fixed anyway: the bullet now states plainly that no
  fail-first test applies to a behaviour-preserving change and replaces it with
  two equivalence checks that can fail.

Questions (recorded, not fixed):

- Does the `index`/submodule consistency change count as a behaviour change for
  the `compare` verb in the narrow case where the index moves mid-snapshot?
  Today's output can encode two index states, tomorrow's one. The doc asserts no
  test depends on the two fields disagreeing without naming how that was
  checked.
- Does interface 2's alternation of six `dev/bin/release-checks` runs require
  tree switching, and is stale `__pycache__` or venv state across checkouts
  accounted for? Suggested mechanism: two git worktrees under
  `~/git/src/worktrees/claude-agoge/`, each with its own environment, plus a
  discarded warm-up run.

Dispatch 1 verified these sections: `## Interfaces & contracts` entries 1-4,
`## Module placement`, `## Data flow`, `## Alternatives considered`,
`## Test strategy outline`. It confirmed the `:431`/`:467` byte-safety argument
and the `_run_git` single-choke-point claim, and confirmed no gate-discarded
scope was smuggled back in. Not weak: seven findings, each anchored to a section
or `file:symbol`.

dispatch 2 (codex): cardinal-sin 0, blocker 4, non-blocker 2, question 0

Cross-model dispatch, model `gpt-6.2-sol`. All four blockers were real and all
four are fixed in the doc:

- **The dedup shifts when the index is observed.** Today's `index` sha is read
  at `:467`, after the submodule recursion and four other git calls; the dedup
  reads it at the `:431` position. Byte-identical for a quiescent repo, but a
  repo mutating mid-snapshot gets one observation instead of two, and a
  mid-snapshot `Fail` now fires at the earlier call. Dispatch 1 had passed over
  this; it was the sharpest finding of the cycle. Fixed: entry 1 now carries an
  explicit index-observation-point contract with both consequences, requires the
  task to confirm them empirically before committing, and withdraws interface 1
  if either check fails. `## Data flow` no longer claims unconditional
  byte-identity - the claim is scoped to a quiescent repo and points at the
  contract.
- **The profile could not establish suite-wide savings.** Timing one snapshot
  through `_run_git` misses the fixture helpers' own git calls, fixture copying,
  python start and imports, and grouping by argument tuple merged the three
  `ls-files --stage -z` sites into one row. Fixed: entry 3 is now two halves -
  per-call-site cost keyed by `(call site, argument tuple)` with cache hits
  recorded separately, plus suite-wide call frequency - adds the fixture git
  calls, `_copy_target`, python start and import time as their own numbers,
  labels any derived figure as an estimate, and states that profiling precedes
  editing.
- **The exit rule could abandon a reachable target.** Step C allowed one cut, so
  step D could close while several individually-small isolation-neutral
  candidates could jointly have closed the gap; raw git time also
  double-counted overlapping candidates; and noisy timings could trigger
  closure. Fixed: the table gained an `overlaps` cell and joint costing, step C
  iterates up to twice recomputing the gap each time, a 10%-spread noise policy
  was added, and step D now has two distinct endings - escape clause (closes the
  PRD) versus **unresolved** (does not). Hitting the iteration cap or failing
  the noise policy is unresolved, never the escape clause.
- **The candidate gate reopened excluded fixture work.** Step B listed the
  `_filter_override_cache` clearing in `snapshot_fixtures.py` as a cuttable
  candidate while `## Module placement` excluded that file and the decision gate
  had discarded its findings. Fixed: step C now defines an explicit authorized
  edit set, that row is marked `in authorized set: no` and costed as evidence
  only, and `## Module placement` was reconciled. The same finding noted that
  only cross-test snapshot sharing had been evaluated while the PRD's own
  isolation-preserving example is reuse *within one test*: alternative D was
  added for it, evaluated good/bad/ugly, and carried into step B as the
  measured candidate to prefer.

Non-blockers (recorded, not fixed):

- The benchmark needs a fully reproducible invocation: the exact command that
  produces the `--durations=15` table, the revisions and tool versions, a
  consistent warm-up policy, and an explicit withdrawal of the 33% claim in the
  closeout, naming the fresh baseline as the denominator and distinguishing it
  from the historical 55.18 s figure.
- The scratch equivalence checks detect unequal bytes and output drift but both
  still pass if the duplicate call is restored. Suggested: add an uncommitted
  call-count assertion scoped to the two `take_snapshot` reads, shown to fail on
  the pre-rework revision and pass with the dedup, without changing the test
  suite.

Not weak: six findings, each anchored to a section or `file:symbol`, and one of
them (the index observation point) refuted a claim both the author and dispatch
1 had accepted.

dispatch 3 (codex): cardinal-sin 0, blocker 4, non-blocker 0, question 0

Verification pass, same model. It closed blocker 4 and judged three of the four
revisions insufficient, and raised one new blocker. The 3-dispatch ceiling is
spent, so these are recorded open rather than fixed: every judgement below was
checked against the doc and the code and found correct.

- **blocker 1: open.** The index-observation-point contract states that a
  mid-snapshot read failure exits 2 with the same stderr line at a different
  position, but nothing verifies it: the removed read's failure can disappear
  entirely, or surface with a different `git <verb> failed` diagnostic, and
  neither scratch equivalence check exercises a mid-snapshot failure. The
  contract asserts the failure behaviour instead of testing it - the same class
  of defect as the original CRITICAL.
- **blocker 2: open.** The per-call-site census cannot be built the way entry 3
  describes. `_run_git`'s immediate caller is `_git` for both `:431` and `:467`,
  so a caller-line key resolves both to `_git:279` and cannot separate them
  without walking a further stack frame, which entry 3 does not say to do. It
  also cannot see `_filter_override_cache` hits, because a cached call never
  reaches `_run_git` at all, so the "cache hit or process spawn" column has no
  source. And suite-wide call counts do not make one slow test's per-call
  timings representative of the other tests.
- **blocker 3: open.** Two defects. Step C's authorized set permits interface
  1's dedup plus *one* further `target_snapshot.py` edit, which can block a cut
  that is only sufficient when two edits are made together - exactly the
  joint-sufficiency case the revision was meant to allow. And
  `## Risks & edge cases` still carries the pre-revision sentence saying that
  irreducibly noisy runs mean "the escape clause applies", which directly
  contradicts the new noise policy's "unresolved, not the escape clause". A doc
  that says both cannot gate anything.
- **blocker 4: closed.** The authorized edit set, the `in authorized set` column
  and the reconciled `## Module placement` resolved the reopened fixture work,
  and alternative D supplied the within-one-test evaluation the PRD asks for.

New blocker raised by this dispatch:

- **Alternative D can turn a `compare` test into a self-comparison.** `_compare`
  (`skills/run-agoge/scripts/snapshot_fixtures.py:159`) takes a fresh snapshot
  and compares it against the baseline `_snap` produced. Feeding the baseline
  back in place of that fresh capture is precisely what the unchanged-target
  tests exist to check, so the reuse can hide a fresh-capture regression while
  every pass and skip count stays at 300 and 2 - a test that passes while
  checking nothing. The PRD's own isolation must-have is not enough of a guard
  here, because the leak is in assertion coverage rather than in state.
  Suggested fix: keep fresh capture in every test exercising the `compare` CLI
  or fresh-snapshot behaviour, limit reuse to tests whose assertions do not
  depend on a second capture, and show each still fails when the behaviour it
  covers regresses.

No new cardinal sin. Not weak: four section-anchored findings, one of which
caught a self-contradiction the author's own revision introduced.

result: failed (open cardinal sins/blockers)
