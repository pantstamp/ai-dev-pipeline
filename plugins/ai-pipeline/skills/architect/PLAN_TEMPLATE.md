# PLAN.md template

The plan must be **self-contained**: a developer or agent can implement it with no context
beyond this file, `{{rules}}` and `.claude/pipeline.md` (whose values, such as
`{{verification}}`, the plan writes out in full). Phase titles are the change's own steps — the developer
skill reuses them in commit messages and the PR description. `pipeline:` is
the version in `PIPELINE_VERSION`, in the folder above this skill's base directory
(`<base directory>/../PIPELINE_VERSION`), so a later retro can tell which pipeline produced it.
`Depends on:` is information for the PR planner; phases are still built one at a time, in their order.

```markdown
# Implementation Plan: {Feature Name}

pipeline: v{X.Y.Z}

## Overview
What the change does and the approach, in a few sentences. List the phases in one line each.

## References
- Spec: `{{feature-docs}}/SPEC.md`
- Project conventions: `{{rules}}`

## Design
The diagrams agreed at the shape stage, as Mermaid. Modules, classes and data flow only — no
signatures.
- **Target state** — the parts this change touches, with new and changed parts marked and
  coloured by the phase that builds them.
- **State diagram** — one per new or changed ViewModel: its states and the events between them.

## Decisions
The forks agreed with the user, one entry each:
- **{Decision}** — why. *Evidence:* {the rule, the good example with file and line, or the documentation;
  or "opinion"}. *Rejected:* {alternative} — why not.

The final design only: not the user's first proposal or how the review got here.

## Observations on existing code
Omit if empty.
- **Deviations** — where this plan deliberately does not follow an existing pattern, and
  why. Anything not recorded here will be implemented as the existing pattern.
- **Notes** — problems spotted nearby that this plan does not touch, for separate triage.

## Phase 1: {what this phase delivers}

Covers: {the spec's criteria this phase completes, such as AC1, AC4 — or "groundwork for AC1"}

Depends on: {each earlier phase whose code it uses or whose files it also changes, with the reason, such as
"Phase 1 (uses `FooRepository`), Phase 2 (same file: `AppModule.kt`)" — or "none"}

### Files to modify
- `path/to/ExistingFile.kt` — what changes

### Files to create
- `path/to/NewFile.kt`
  - Class: `ClassName`
  - Key methods: `methodName(params): ReturnType`
  - Implementation notes: ...

### Database migration
If applicable — SQL, version bump, exported schema.

### Previews to add
If the phase adds or changes a screen — one per visual state, with the `UiState` it renders.

### Tests
- `path/to/FooTest.kt`
  - `shouldDoXWhenY` — what it asserts

If the phase adds or changes a ViewModel whose events start work, include its event × state
table; every cell where work is pending or running names its test:

| Event | Idle | Pending | Running | Error | Content |
|---|---|---|---|---|---|
| `Refresh` | ignored — `shouldIgnoreRefreshWhenIdle` | … | … | … | … |

### Pull requests
Added by the PR planner. Without it, the plan is one PR.

## Verification
{date} · {verdict} · {N} findings — or "Skipped by the user", or "Not run" and why.
- **Fixed** — {finding, in a few words}
- **Decided by the user** — {finding: the choice}
- **Overridden by the user** — {a finding that is true and stays as it is: why}
- **Rejected** — {finding: what disproves it}

## Implementation Notes
Cross-cutting concerns, gotchas, and anything a later phase depends on.
```
