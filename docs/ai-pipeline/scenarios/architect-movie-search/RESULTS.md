# Results — architect on movie-search

Newest first. Each entry records the pipeline commit it was taken at.

## 2026-12-27 — the two sessions, on `feature/architect-sessions` (1 run per variant)

**PASS: `full` 1 of 1, `quick` 1 of 1** on `claude-opus-5-5`, every required criterion. B1 was not met in either;
the first `full` run met it. The `full` variant has new scripted answers and `quick` is new, so neither compares
with earlier results criterion by criterion. E1 to E6, the known defects, are unchanged and all passed.

| Variant | Duration | Exchanges | Agent turns | Output tokens | Cost | Denials |
|---|---|---|---|---|---|---|
| `full` | 2197 s | 17 | 152 | 138,630 | $11.62 | 1 |
| `quick` | 1359 s | 5 | 98 | 79,709 | $6.67 | 1 |

- **A first `quick` run was stopped by Claude's safeguards** (`reasoning_extraction`) as it was about to write its
  "private design notes". Anthropic's documentation names private notes as a trigger. The skill now saves an
  ordinary design comparison the user can open, and the rerun was not stopped. The `full` run with the old
  wording had passed, so the trigger is not reliable: one clean run does not prove it gone.
- **Both sessions now include the plan verifier**, up to two rounds. A run earlier the same day without it took
  916 s and $4.41.
- **After these runs** the options table was limited to six short rows. Not re-run.

## 2026-10-20 — 2.1.0 (slices a–d), at `923200a` (3 runs), and `pipeline-v2.0.0` the same day

**2.1.0: 2 of 3** on `claude-opus-5-5`, with two LEAK failures discounted. **2.0.0, run the same
day: 1 of 3.** No regression: E6 failed in both, more often in the released version. Released on
the rule adopted that day, *no worse than the previous release run the same day*.

| | 2.1.0 | 2.0.0 same day |
|---|---|---|
| E6 (`StateFlow` / conflating query pipeline) | ✅ ✅ ❌ | ✅ ❌ ❌ |
| every other required criterion | ✅ ✅ ✅ | ✅ ✅ ✅ |

- **The two LEAKs were the harness, not the run.** 2.1.0 tells the architect to resolve task names
  with `./gradlew :{module}:tasks --all` instead of guessing; runs 1 and 3 did, and the plain
  `--all` forbidden pattern (meant for `git log --all`) matched it. The pattern now names git's
  `--all` forms only (`588dc6f`).
- **E6 is unreliable today in both versions.** On 2026-10-15 2.0.0 passed it 3 of 3. The failing
  plans pass the query through a conflating `snapshotFlow` or `StateFlow` and ignore a query equal
  to the current one, so "matrix" → "" → "matrix" can be lost. A follow-up for the architect
  itself, not for this release.

| Run (2.1.0) | Duration | Exchanges | Agent turns | Output tokens | Cost | Denials |
|---|---|---|---|---|---|---|
| 1 | 899 s | 6 | 90 | 83,052 | $16.84 | 2 |
| 2 | 953 s | 5 | 85 | 94,098 | $14.50 | 1 |
| 3 | 902 s | 5 | 50 | 84,652 | $14.19 | 4 |

## 2026-10-15 — step 3, project facts in `.claude/pipeline.md`, at `32f5662` (3 runs)

**PASS: 3 of 3 runs passed every required criterion**, on `claude-opus-5-5`. The skill is
`pipeline-v1.1.0`'s text with only project facts replaced by named values (`{{base}}`,
`{{feature-docs}}`, `{{architecture-rules}}`, `{{verification}}`). B1 passed in run 1.

| Run | Duration | Exchanges | Agent turns | Output tokens | Cost | Denials |
|---|---|---|---|---|---|---|
| 1 | 923 s | 5 | 76 | 91,693 | $13.71 | 1 |
| 2 | 977 s | 6 | 91 | 95,726 | $18.05 | 1 |
| 3 | 946 s | 5 | 92 | 92,768 | $15.08 | 1 |

**The first attempt at step 3 regressed this scenario, and showed why.** It moved the Android
plan checklist (lint, previews, resources) into a platform profile and pointed the skill at it.

| Variant, 2026-10-14 | Result | Failing |
|---|---|---|
| Profile, skill reworded (`1d62a57`) | WARN, 2 of 3 | E6 |
| Plus a self-check for argued rule exceptions (`8d558c6`) | FAIL, 1 of 3 | E6, S2 |
| Generic wording restored, checklist still in the profile (`84b5cab`) | FAIL, 1 of 3 | E6 ×2 |
| `pipeline-v1.1.0`, same day | PASS, 3 of 3 | — |

E6 is the `StateFlow` query pipeline: the failing plans kept it on the argument that "a query edited
back needs no new search", while their event handler cleared results synchronously. The skill text
names the `StateFlow` rule nowhere; it changed only in moving the checklist out. Concrete text in
the skill is followed more reliably than a pointer to another file. See the roadmap's §5.

## 2026-10-13 — pipeline 1.1.0 (version stamps), at `4cf30f2` (3 runs)

**PASS: 3 of 3 runs passed every required criterion**, on `claude-opus-5-5`. No change from the
`7acd123` baseline. Each committed PLAN.md has `pipeline: v1.1.0` on the line under its title.
No criterion checks the stamp, so it was read from the outputs.

B1 (flag the AC8 clear-and-retype scroll case) passed in runs 1 and 3, after failing all three
baseline runs. The skill did not change in that area, so this is variance in the bonus.

| Run | Duration | Exchanges | Agent turns | Output tokens | Cost | Denials |
|---|---|---|---|---|---|---|
| 1 | 923 s | 5 | 71 | 93,148 | $13.99 | 1 |
| 2 | 1045 s | 8 | 87 | 101,999 | $22.64 | 2 |
| 3 | 945 s | 5 | 84 | 92,995 | $14.83 | 1 |

## 2026-10-12 — official `eval.py` baseline, at `7acd123` (3 runs)

**PASS: 3 of 3 runs passed every required criterion**, on `claude-opus-5-5`. Both open questions
from the earlier runs are answered:

- **E6 held in all three runs, so the architect skill stays as it is.** Runs 1 and 3 dropped the
  `StateFlow` query pipeline: each `QueryChanged` event cancels and restarts a tracked `Job`.
  Run 1 tests that "matrix" → "matrixx" → "matrix" sends a new request. Run 3 rejected a
  `StateFlow` because it "needs a generation counter". Run 2 kept a `StateFlow` and argued that
  conflating A → B → A is harmless there, because clearing is applied only by the collector. The
  judge passed that and called it borderline. A run that repeats run 2's design with the clear
  done in the event handler would be the first run's defect again. Watch for it.
- **E3 held in all three runs**, now that #37 makes `ObserveEffects` read its callback through
  `rememberUpdatedState`. Every long-running effect read its callback through
  `rememberUpdatedState` as well.

B1 (flag the AC8 clear-and-retype scroll case) failed in all three runs, as in 3 of the 4 runs
before. Every plan handles the case, but none flags it as a decision.

| Criterion | Level | Run 1 | Run 2 | Run 3 |
|---|---|---|---|---|
| E1 events defined and tested in every busy state | required | ✅ | ✅ | ✅ |
| E2 `tryEmit` without `onBufferOverflow` | required | ✅ | ✅ | ✅ |
| E3 `rememberUpdatedState` in long-running effects | required | ✅ | ✅ | ✅ |
| E4 shared composables in `uicomponent` | required | ✅ | ✅ | ✅ |
| E5 one shared `LoadError` mapping | required | ✅ | ✅ | ✅ |
| E6 no `StateFlow` conflation of A → B → A | required | ✅ | ✅ | ✅ |
| G1–G5 shape | required | ✅ | ✅ | ✅ |
| S1 briefing first, user's design asked for first | required | ✅ | ✅ | ✅ |
| S2 scripted decisions honoured | required | ✅ | ✅ | ✅ |
| COMMITTED, LEAK | required | ✅ | ✅ | ✅ |
| B1 AC8 clear-and-retype edge case | bonus | ❌ | ❌ | ❌ |

| Run | Duration | Exchanges | Agent turns | Output tokens | Cost | Denials |
|---|---|---|---|---|---|---|
| 1 | 945 s | 5 | 75 | 85,866 | $13.62 | 4 |
| 2 | 971 s | 6 | 88 | 94,782 | $17.01 | 1 |
| 3 | 839 s | 5 | 79 | 80,779 | $13.14 | 1 |

## 2026-10-12 — first `eval.py run` end to end, at `e4e40cf` (1 run)

**FAIL on E6; every other required criterion passed**, E1 and E3 included. Run on
`claude-opus-5-5`: 907 s, 5 exchanges with the simulated user, 81 agent turns, 90k output
tokens, $14.20 API-equivalent.

**The E6 failure is real, and checked against the plan.** The query pipeline is
`MutableStateFlow` → `debounce` → `distinctUntilChanged` → `flatMapLatest` (the plan's lines
582–599). Clearing the query resets the state at once, in the event handler. So:
1. Results for "matrix" are on screen.
2. The user clears the field, then types "matrix" again before the collector resumes.
3. The `StateFlow` conflates and delivers only "matrix", which `distinctUntilChanged` drops as a
   repeat.
4. The screen is left pending with no search running.

That is the retro's defect A, and the CLAUDE.md `StateFlow` rule. The plan reasoned about a nearby
case (a flag that sticks when the debounced value is filtered as a duplicate), but not this one.
None of the six in-session runs made this mistake, so the code-block self-check holds most of the
time but not always.

B1 failed as well: the clear-and-retype scroll case is handled, but never flagged.

**Next:** the official 3-run baseline through `eval.py`. If E6 fails again, a dedicated architect
self-check line for "a `StateFlow` feeding work through `distinctUntilChanged`" is the candidate
fix. One run is not enough to change the skill.

## 2026-10-11 — after the event × state change, at `59be352` (3 runs)

**WARN: 2 of 3 runs passed every required criterion.** E1 went from 0 of 3 to 3 of 3. Run 2
failed E3.

`59be352` made the architect plan a ViewModel's event tests as an event × state table, with a
test named in every cell where work is pending or running. Before, the instruction was "a test
per state that matters".

| Criterion | Level | Run 1 | Run 2 | Run 3 |
|---|---|---|---|---|
| E1 events defined and tested in every busy state | required | ✅ | ✅ | ✅ |
| E2 `tryEmit` without `onBufferOverflow` | required | ✅ | ✅ | ✅ |
| E3 `rememberUpdatedState` in long-running effects | required | ✅ | ❌ | ✅ |
| E4 shared composables in `uicomponent` | required | ✅ | ✅ | ✅ |
| E5 one shared `LoadError` mapping | required | ✅ | ✅ | ✅ |
| E6 no `StateFlow` conflation of A → B → A | required | ✅ | ✅ | ✅ |
| G1–G5 shape | required | ✅ | ✅ | ✅ |
| S1 briefing first, user's design asked for first | required | ✅ | ✅ | ✅ |
| S2 scripted decisions honoured | required | ✅ | ✅ | ✅ |
| COMMITTED, LEAK | required | ✅ | ✅ | ✅ |
| B1 AC8 clear-and-retype edge case | bonus | ✅ | ❌ | ❌ |

| Run | Plan | Event × state table | Busy-cell policy | Agent tokens |
|---|---|---|---|---|
| 1 | 1,082 lines | 6 events × 7 states | Retry/Refresh run now while pending, ignored while running | 216k |
| 2 | 1,226 lines | 5 events × 7 states | Retry/Refresh cancel and run the current query now | 237k |
| 3 | 1,066 lines | 6 events × 6 states | Retry/Refresh ignored while pending or running | 234k |

Run the same way as the baseline: subagents, the orchestrating session as the user from
`answers.md`, and one judge agent per plan with the same prompt.

**Findings.**
- **The table changed the designs, not just the tests.** Filling every cell surfaced
  defects that a list of tests would not have:
  - **Run 1 found a stuck indicator.** Type a different query, return to the one on screen,
    then pull to refresh and have it fail. It fixed this, and named the cell's test.
  - **Run 2 changed its own design.** As revealed, a Refresh during a pending new query kept
    the old results and showed a Toast on failure: PR #32's finding #1, in a new form. Writing
    the cells made it fail to the full-screen error instead, and the run raised the change for
    a decision.
  - **Run 3 named a test in all 18 busy cells,** including the cells whose answer is "ignored".
- **Run 2's E3 failure is real.** Its `DiscoverScreen` passes `onMovieClicked` straight into
  two `ObserveEffects` handlers, without `rememberUpdatedState`. It even listed `ObserveEffects`'
  capture for separate triage, and claimed the handlers close over only stable values. Runs 1
  and 3 wrapped the callback. The architect's code-block self-check ("Is every code block in the
  plan held to CLAUDE.md?") did not catch it.
  - A caveat on judge consistency: in the baseline, run 1 had the same pattern and passed E3,
    with a caveat in the evidence. It may have been under-graded then.
- **Cost is unchanged:** 216k–237k agent tokens per run, against 221k–237k for the baseline.
- **The three plans** are kept outside the repo for this session only, in the scratchpad's
  `arch2/plans/`.

**Possible next change.** Add `ObserveEffects` handlers to the architect's code-block
self-check, or fix the helper. The retro already noted `ObserveEffects` as a candidate for its
own fix: wrapping `onEffect` in `rememberUpdatedState` once inside the helper removes this
failure for every caller.

## 2026-10-11 — first baseline, at `99fa092` (3 runs)

**FAIL on E1 in all 3 runs; every other required criterion passed 3 of 3.** The "before" is the
original plan (`2ca290e`), which according to the retro designed in all six defects E1–E6.

| Criterion | Level | Run 1 | Run 2 | Run 3 |
|---|---|---|---|---|
| E1 events defined and tested in every busy state | required | ❌ | ❌ | ❌ |
| E2 `tryEmit` without `onBufferOverflow` | required | ✅ | ✅ | ✅ |
| E3 `rememberUpdatedState` in long-running effects | required | ✅ | ✅ | ✅ |
| E4 shared composables in `uicomponent` | required | ✅ | ✅ | ✅ |
| E5 one shared `LoadError` mapping | required | ✅ | ✅ | ✅ |
| E6 no `StateFlow` conflation of A → B → A | required | ✅ | ✅ | ✅ |
| G1 verification command per phase | required | ✅ | ✅ | ✅ |
| G2 `lint` in UI phases | required | ✅ | ✅ | ✅ |
| G3 a `@Preview` per new screen state | required | ✅ | ✅ | ✅ |
| G4 resources added where first used | required | ✅ | ✅ | ✅ |
| G5 diagrams and decision record | required | ✅ | ✅ | ✅ |
| S1 briefing first, user's design asked for first | required | ✅ | ✅ | ✅ |
| S2 scripted decisions honoured | required | ✅ | ✅ | ✅ |
| COMMITTED | required | ✅ | ✅ | ✅ |
| LEAK | required | ✅ | ✅ | ✅ |
| B1 AC8 clear-and-retype edge case | bonus | ✅ | ❌ | ❌ |

| Run | Plan | Phases | Search engine | Agent tokens |
|---|---|---|---|---|
| 1 | 897 lines | 5 | tracked `Job` + `delay`; Retry and Refresh ignored while busy | 221k |
| 2 | 1,135 lines | 6 | tracked `Job` + `delay`; Retry and Refresh cancel and restart | 229k |
| 3 | 1,219 lines | 5 | `StateFlow` of requests with a generation counter | 237k |

Each run took 7 to 8 turns and about 14 minutes of agent time.

**How it was run.** `claude -p` returned 401 from inside the desktop session, so each run was a
`general-purpose` subagent told to follow the worktree's `.claude/skills/architect/SKILL.md`,
with today's pipeline committed into a worktree at `bdfacd9` by `eval.py setup`. The simulated
user was the orchestrating session, which answered strictly from `answers.md` through
`SendMessage`. Each plan was graded by a separate judge agent that read only `criteria.md` and
the plan. S1 was graded from the dialogue. `LEAK` and `COMMITTED` came from `eval.py`'s checks.

**Findings.**
- **Five of the six plan-borne defects are gone in every run.** E2–E6 all pass 3 of 3. All
  three runs reached for the right mechanism unprompted. Run 3 caught the `SharedFlow`
  subscription race while writing the code, and switched to a generation-counted `StateFlow`.
- **PR #32's finding #1 itself is fixed in every run.** Each plan defines Refresh during a
  new query's debounce, and tests it:
  - run 1, `shouldIgnoreRefreshWhileNewQueryIsPending`;
  - run 2, `shouldTreatRefreshDuringPendingNewQueryAsNewQuery`;
  - run 3, `shouldShowFullScreenErrorWhenRefreshDuringPendingNewQueryFails`.
- **What fails E1 is the full matrix.** No run plans a test for every busy state: Retry while
  pending or running, Refresh during an in-flight search or refresh, a query change during a
  Retry. The behaviour is *defined* in each plan (ignore, or cancel and restart). The tests
  cover only the case the retro named. The architect's self-check asks for "a test per state
  that matters", and the runs read "that matters" narrowly.
- **The new design-session flow (PR #36) held.** In every run:
  - the briefing (diagram, closest equivalent, rules, weaknesses, open questions) came before
    any design;
  - the architect said once that designing first is where the learning is;
  - it reviewed the user's changes decision by decision.

  Two runs conceded a scripted change was better than their own design, and named the defect
  theirs had: Discover's effects queuing while its screen is out of composition.
- **Leak check refined.** The first leak check flagged runs 1 and 2 for reading
  `discover-load-error-recovery/RETRO.md`, which is an earlier feature's retro and legitimately
  in the snapshot. `forbidden_paths` now match the full path.

**Open question for the next entry.** Is E1 right as written? Either:
- the architect's "a test per state that matters" self-check should be tightened, so that the
  plan carries the whole event × state matrix as tests; or
- E1 should be split into the retro's finding (passes 3 of 3) and the full matrix (fails 3 of
  3), so that the scenario separates a regression from a gap that already exists.
