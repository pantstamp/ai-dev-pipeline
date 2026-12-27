# Pipeline config

The facts about this project that the pipeline skills and agents need. A name in double braces in
a skill or agent, such as `{{base}}`, stands for the value in this table.

Only facts go here — branches, paths, commands, tool names. How a stage works, and what is true of
every Android project, stays in the skills. `CLAUDE.md` stays the project's coding rules.

**Every value is required.** A stage that needs one that is missing or empty stops and says which;
it never guesses.

**`none` means the project has no such tool.** A step that uses it is skipped, and the stage's
report says so. `none` is not empty: an empty or missing value still stops the stage. Only names
marked in the table may be `none`.

**Write values as plain names and commands. Name a path only if it exists in this project.** A
project may check its AI-instruction files for paths that do not exist, and this file is one.

| Name | Value | May be `none` | Meaning |
|---|---|---|---|
| `{{base}}` | `master` | no | The branch features start from and PRs target |
| `{{feat-prefix}}` | `feature/` | no | Branch prefix for a `feat` change |
| `{{fix-prefix}}` | `fix/` | no | Branch prefix for a `fix` change |
| `{{retro-prefix}}` | `docs/` | no | Branch prefix for a retrospective |
| `{{feature-docs}}` | `docs/features/{feature-name}` | no | Folder holding a feature's `SPEC.md`, `PLAN.md` and `RETRO.md` |
| `{{pipeline-files}}` | `committed` | no | `committed`: SPEC.md, PLAN.md and RETRO.md are committed, and the PR links them. `private`: no pipeline file, and no mention of one, reaches git or the PR; they stay on this machine, hidden through `.git/info/exclude` |
| `{{hosting}}` | GitHub, through the `gh` CLI | no | The code host. Supported: GitHub (`gh`) and GitLab (`glab`); the skills have steps for each. Any other value means stop and say so |
| `{{pr-size}}` | `500` | no | About how many changed lines, tests included, a PR should stay under. Above it the PR planner suggests a split; the user decides |
| `{{issues}}` | GitHub issues (`gh`) | yes | Where the product owner reads an issue: GitHub issues (`gh`), GitLab issues (`glab`), `Jira (Atlassian connector)`, `Jira (acli)`, or `none` (the user pastes the text) |
| `{{pre-flight}}` | `./gradlew spotlessCheck :test:konsist:test test assembleDebug lint` | no | Mirrors CI (`.github/workflows/build.yml`): same tasks, same order. If the workflow changes, change this |
| `{{format-fix}}` | `./gradlew spotlessApply` | yes | Fixes the formatting step of `{{pre-flight}}` |
| `{{formatter}}` | Spotless (ktlint) | yes | The formatting step of `{{pre-flight}}`: `spotlessCheck` |
| `{{verification}}` | `./gradlew :test:konsist:testDebugUnitTest :{module}:testDebugUnitTest assembleDebug` | no | A phase's verification command: one test task per module the phase touches. Runs after every phase, so keep it fast: add the architecture-rule task if it takes seconds, leave lint out |
| `{{architecture-rules}}` | Konsist | yes | The tool enforcing architecture, layering and naming rules; its step in `{{pre-flight}}` is `:test:konsist:test` |
| `{{architecture-rules-home}}` | `test/konsist` | yes | Where a new architecture rule is written |
| `{{rules}}` | `CLAUDE.md` | no | The files holding the project's coding rules, read before planning or writing code |
| `{{rules-home}}` | `CLAUDE.md` | no | Where a new coding rule is written |
| `{{good-examples}}` | `none` | yes | Features or classes this project is proud of, with their paths. The architect copies their patterns and names them as evidence, instead of whatever code is nearest |
| `{{lessons}}` | `docs/features/LESSONS.md` | yes | The plan lessons from earlier features, read by the architect and the plan verifier, and looked after by review triage and the retrospective. An existing file keeps its style; a missing one is created when the first lesson comes. If git does not track it, it is treated as private. `none`: lessons go to the rules or stay in `RETRO.md` |
| `{{rule-review}}` | "Flow and coroutines", "Compose", "MVI pattern" | yes | The sections or files of `{{rules}}` whose rules the toolchain cannot check |
| `{{lint}}` | `./gradlew lint`; warnings fail it (`warningsAsErrors`) | yes | The lint task and whether warnings fail it. Phases do not run it; the pre-PR check does, as a step of `{{pre-flight}}` |
| `{{residue-extra}}` | unused imports — Spotless in this project does not flag them | yes | Residue the gate looks for beyond the skills' own list |
| `{{review}}` | comment `@claude-review` on the PR | yes | How an automated review is requested (opt-in: it costs API credits) |
| `{{review-prompt}}` | `.github/workflows/claude-review.yml` | yes | Where the automated reviewer's prompt is |

**Reading the pre-flight:** its output is long, so pipe it through `pre-pr-facts --build-log` (or `tail -n 60`), never redirect it
into a file. The pipe hides the exit code: read `BUILD SUCCESSFUL` or `BUILD FAILED` in the tail.
Gradle keeps the requested order, so the cheap checks fail first and the run stops at the first
failure.
