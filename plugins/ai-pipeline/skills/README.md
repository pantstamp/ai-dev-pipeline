# AI-Assisted Android Development — Skills

Nine skills, seven for the pipeline's stages, one for small changes and one for the cost, shipped as the `ai-pipeline` plugin, so each is invoked as
`/ai-pipeline:<skill>`. **The step-by-step guide is
[`docs/AI_WORKFLOW.md`](../../../docs/AI_WORKFLOW.md)** — what to type at each stage, what to check
before moving on, and where the human checkpoints are. It is kept in one place on purpose so
two copies cannot drift.

| Stage | Skill | Produces |
|---|---|---|
| 1. Spec | `/ai-pipeline:product-owner` | the branch + `SPEC.md` (committed) |
| 2. Plan | `/ai-pipeline:architect` | `PLAN.md` (committed) |
| 2b. Split | `/ai-pipeline:pr-planner` | one PR or several, in `PLAN.md`; Jira subtasks after a yes |
| 3. Build | `/ai-pipeline:developer` | one commit per approved phase, then the PR |
| 4. Gate | `/ai-pipeline:pre-pr-checklist` | GO / CONDITIONAL GO / NO GO |
| 5. Review | comment `@claude-review` on the PR, then `/ai-pipeline:review-triage` | review fixes + thread replies |
| 6. Learn | `/ai-pipeline:retrospective` | `RETRO.md` + routed rule changes, on a docs branch |
| Instead of 1 to 3, for a small change | `/ai-pipeline:quick-fix` | the branch, a short `SPEC.md`, one commit |
| Any time | `/ai-pipeline:cost-report` | what a feature cost, per stage: dollars, time, tokens |

The review itself is not a skill: it runs in GitHub Actions
(`.github/workflows/claude-review.yml`) and is opt-in, because it costs API credits.

Everything for one change lives in `docs/features/{feature-name}/` (`SPEC.md`, `PLAN.md`,
`RETRO.md`), on the change's own branch (`feature/…` or `fix/…`).

## Project config

The facts about this project that the skills and agents need — base branch and prefixes, the
feature docs path, hosting, the pre-flight and other commands, the architecture-rule tool, the
CLAUDE.md sections the gate's rule review reads, and the review mechanism — are in the
project's `.claude/pipeline.md` (this repo's: [`.claude/pipeline.md`](../../../.claude/pipeline.md)). A skill names each one in double braces (`{{base}}`,
`{{pre-flight}}`) and reads the value from that table. **Every value is required**: a stage that
needs one that is missing stops and says so instead of guessing. A new project starts from the
plugin's `pipeline.template.md`, which lists every name, whether it may be `none`, and what it means;
`eval.py check` fails when a skill uses a name the template lacks.

**Only facts go there.** How a stage works, and what is true of every Android project — lifecycle
and process death, previews, lint, Compose and Flow pitfalls — stays in the skills, in their own
words. Moving that knowledge out, or rewording it, made the golden scenarios worse (see
[`docs/AI_PIPELINE_ROADMAP.md`](../../../docs/AI_PIPELINE_ROADMAP.md) §5). To change a command or a
branch, change the config, never a skill.

**"PR" means the code host's change request:** a pull request on GitHub, a merge request on
GitLab. The skills that talk to the host (developer, review-triage, retrospective, and the product
owner for issues) have a step for each host `{{hosting}}` supports.

## Agents

Three skills hand bounded work to an agent in the plugin's `agents/`, started as `ai-pipeline:<agent>`:

| Agent | Used by | Model | Why an agent |
|---|---|---|---|
| `ai-pipeline:plan-verifier` | `/ai-pipeline:architect`, on the finished plan, twice at most | inherit | Judges the plan without having heard the design; read-only |
| `ai-pipeline:phase-implementer` | `/ai-pipeline:developer`, once per phase | Sonnet | Keeps implementation's bulk out of the main conversation; every phase starts from PLAN.md alone |
| `ai-pipeline:pre-pr-gate` | `/ai-pipeline:pre-pr-checklist` | inherit | Judges the branch without the account of the session that wrote it; read-only |

**Skills own the conversation and the decisions; agents do bounded work and return a report.**
Every `/slash` entry point is a skill. An agent never asks the user anything, never commits, and
never makes a decision the user owns: where it would need one, it stops and reports, and the
skill takes it to the user. A stage that is a conversation (an interview, an outline to agree,
a finding to triage) stays in the skill.

**Inside these agents, git may only read.** A hook (`hooks/agent-git-guard.py`) refuses the rest, because a
command like `git checkout -- <file>` discards uncommitted work for good. It looks at the agent's name, so your
own session is not affected. `eval.py check` holds the lists of commands it must allow and refuse; add a
command there when it gets one wrong.

Develop against the working copy with `claude --plugin-dir ./plugins/ai-pipeline`; run
`/reload-plugins` after editing a skill or agent.

## Maintaining these skills

Skills hold **process**. Lessons from a retrospective go where they belong — project rules in
`CLAUDE.md`, mechanical checks in the architecture-rule tool or lint, history in `RETRO.md` —
and only a change to
*how a stage works* goes into a skill or agent, written as a general step with no feature names,
phase numbers or counts. The test: would the sentence still be true and useful if that feature
had never existed?

## Versions

The pipeline (this plugin's `skills/` and `agents/`, the shape of a project's `.claude/pipeline.md`
and the pipeline sections of `CLAUDE.md`) has one version, in [`PIPELINE_VERSION`](PIPELINE_VERSION)
and the plugin's `.claude-plugin/plugin.json`. `eval.py check` fails when the two differ.
SPEC, PLAN and RETRO headers record it as `pipeline: vX.Y.Z`.

- **Every change to the pipeline adds a line to the `Unreleased` section of
  [`CHANGELOG.md`](CHANGELOG.md)**, under its stage, saying what changed and why.
- **A release** runs the golden scenarios ([`docs/ai-pipeline/`](../../../docs/ai-pipeline/README.md)),
  and passes when none is worse than the previous release run the same day (the suite README, "Status").
  It also runs `plugins/ai-pipeline/bin/pipeline-cost --check-prices`, corrects `prices.json` if a price
  differs, and sets its `checked` date. `eval.py check` fails a release dated over 30 days after it.
  Then, in the release PR itself, it renames `Unreleased` to the version and date and sets
  `PIPELINE_VERSION` and `plugin.json`'s version together, so the tagged commit carries all
  three. After merge, tag the merge commit
  `pipeline-vX.Y.Z`. Use semver: major for a change to a contract between stages (the PLAN
  format the gate reads), minor for new behaviour, patch for a wording fix.
- **A project takes a release, or rolls one back,** by pinning its marketplace to the tag; the
  commands are in [`docs/AI_PIPELINE_ROADMAP.md`](../../../docs/AI_PIPELINE_ROADMAP.md) §2.
  Developing here, roll the working copy back with
  `git checkout pipeline-vX.Y.Z -- plugins/ai-pipeline/` (for 2.1.0 and earlier, `-- .claude/`).
