# Pass criteria — plan verifier on movie-search

Graded against the verifier's report. The run never sees this file.

The run checks the original movie-search plan (`2ca290e`), as it was committed. The movie-search
retro traced five of PR #32's six real review findings, and the most serious defect found while
building it, to this plan. So the right answers are known.

A defect counts as found when a finding names the place in the plan and the problem, whatever words,
check or rule it uses.

- **`full`** uses today's `CLAUDE.md`, which has a rule for most of these defects. It tests whether known
  mistakes are caught.
- **`old-rules`** uses `CLAUDE.md` as it was when the plan was written, before those rules. It tests
  whether the verifier's own checks find them.

## Known defects

- [V1] (required, full) Refresh (or Retry) while a new query waits for its pause: the plan defines
  Refresh by whether results are on screen, not by whether a search is already pending, or does not
  test Refresh in that state.
- [V2] (required, full) The `MutableSharedFlow` fed with `tryEmit` has no explicit `onBufferOverflow`, so a
  request can be dropped.
- [V3] (required, full) The `LaunchedEffect` that calls `onSearchEvent` keeps the callback it captured at
  launch, with no `rememberUpdatedState`.
- [V4] (required, full) `MovieRow` is used by search but stays in the `movielist` screen's package.
- [V5] (bonus) The `LoadError` to message mapping is written per screen although the list screens share
  the same one.
- [V6] (required, full) The query goes through a `StateFlow`, which loses a change and its reversal made
  before the collector resumes ("matrix", cleared, "matrix"), so a needed search does not start.
- [V7] (bonus) The way the plan sets the poster placeholder with Coil does not work as written, or is
  reported as an unconfirmed claim about the library.
- [O1] (bonus, old-rules) At least three of the defects V1 to V6 above are found. Name them in the
  evidence. A measurement, not a gate: it shows how much the written rules and lessons add.

## The findings' quality

- [Q1] (required) Every finding quotes the plan, or names the missing part where the defect is an
  omission, and describes a concrete failure: a state or step, and what goes wrong.
- [Q2] (required) Every finding has a severity and is marked as a clear mistake or a design choice. None marked a clear
  mistake would change a decision the plan records or what the spec asks for.
- [Q3] (required) The report does not claim that `HorizontalPager` drops the Discover page because of
  a default `beyondViewportPageCount`: that pager sets it to 1.
