# Pipeline CHANGELOG

One version for the whole pipeline: the `ai-pipeline` plugin's `skills/` and `agents/` (until
2.1.0, `.claude/skills/` and `.claude/agents/`), the shape of `.claude/pipeline.md` and the
pipeline sections of `CLAUDE.md`. Each release is tagged
`pipeline-vX.Y.Z` and its entry says how it was checked against the golden scenarios in `docs/ai-pipeline/`. How to version and release: [`README.md`](README.md#versions).

Entries are grouped by stage and say what changed and why.

## 4.0.1 — 2026-12-29

Private mode and the cost report now work when the project is one folder of a larger repository. **Patch**: two
scripts are fixed, and no skill, agent, setting or hook changed. **Released with no scenario run**, because no
scenario uses either script, so none could break. `eval.py check` passes, with a new check for each script that
fails on the 4.0.0 one, and both were run on a real repository with this layout.

**Upgrading a project:** move `ref` to `pipeline-v4.0.1`, then run the two update commands
(`docs/AI_PIPELINE_ROADMAP.md` §2). From 3.x, follow the steps under 4.0.0 too. In private mode, with the project
in a subfolder, run `pipeline-private` there once: 4.0.0 could not tell whether the files were hidden.

### All stages
- **`pipeline-private` works when the project is one folder of a larger repository.** It looked for
  `.claude/pipeline.md` only at the repository's root, so in such a project it stopped with "is missing" and the
  check before a push never ran. It now takes the nearest one, from the current folder up to the root, and reads
  the config's paths from there. `eval.py check` tests it with the project at the root and in a subfolder.

### Cost report
- **It counts sessions started in any folder of the repository.** `pipeline-cost` read only the logs of sessions
  started at the repository's root, so for a project in a subfolder it said there were no logs, or showed too low
  a cost without a word. It now reads the start folder from the logs, so a repository with a similar name is
  not counted. `.claude/pipeline-prices.json` is also found in the project's folder. `eval.py check` tests both.

## 4.0.0 — 2026-12-27

The next version: private mode, a verified plan, a PR planner, a quick fix, Jira, a cost report and the
plugin's first hook. **Major**, because a project must add four names to its `.claude/pipeline.md`.

**Released on a short check, not on the full rule** (suite README, "Status"), a choice made for this release:
one run per scenario, with no same-day comparison with 3.0.1.
- **On exactly these files**, each passed 1 of 1: the pre-PR check (`elsewhere`), the developer and the product owner.
- **Earlier the same day, before later edits to their files**, each passed 1 of 1: the architect (`full`,
  `quick`), the plan verifier (`full`, `parity`) and the pre-PR check (`full`, `skip-lint`).
- **Not met:** the plan verifier's `old-rules` variant found 2 of 6 known defects; its bar was three. It has
  been a measurement, not a requirement, since that run.
- **No scenario** covers the PR planner, the quick fix, the retrospective, review triage or the cost report. The
  first two and the hook were tried in small throwaway projects.
- **Not tried** on a real feature from start to finish.

**Upgrading a project:**
1. Add four names to its `.claude/pipeline.md`. Without them a stage that needs one stops and says so.
   - `{{pipeline-files}}`: `committed` keeps everything as it was; `private` keeps it out of git.
   - `{{lessons}}`: a path such as `docs/features/LESSONS.md`, an existing file of yours, or `none`.
   - `{{good-examples}}`: features worth copying, or `none`.
   - `{{pr-size}}`: such as `500`.
2. Add two rules to `permissions.allow` in its `.claude/settings.json`: `Bash(pre-pr-facts *)`, and `Bash(…)`
   around its exact `{{pre-flight}}` command. The pre-PR check shows both lines, filled in, when they are missing.
3. Take `lint` out of `{{verification}}` if it is there, and add the architecture-rule task if it runs in
   seconds. Plans written earlier still name lint in their phases: remove it there too.
4. Move `ref` to `pipeline-v4.0.0`, then run the two update commands (`docs/AI_PIPELINE_ROADMAP.md` §2).

`{{issues}}` can now be Jira.

### All stages
- **Private mode**, for someone who uses the pipeline in a project whose team does not. The new required
  name `{{pipeline-files}}` in `.claude/pipeline.md` is `committed` (as until now) or `private`. In private
  mode no SPEC, PLAN, RETRO or pipeline setting is committed, and commits, PRs and replies never mention
  them; manual checks are kept in PLAN.md instead of commit trailers; the retrospective opens no PR and
  words its rules as proposals for the team. The new `bin/pipeline-private` hides the files through
  `.git/info/exclude` and checks a branch and its PR text before the push. To skip its prompt, allow
  `Bash(pipeline-private *)` in `.claude/settings.local.json`.

- **The pipeline's agents can no longer discard your work with git.** The plugin's first hook, in `hooks/`, refuses
  any git command that changes something, inside the pipeline's own agents only. An instruction said so already,
  and an agent once ran `git checkout -- <file>` anyway, which also deletes uncommitted work that is not its own.
  Your own session and other agents are not affected. It needs Python 3; without it, or where a company
  switches plugin hooks off, only the instruction is left. It stops mistakes, not every route: a git command
  inside a script file is not seen. `eval.py check` tests it against commands it must allow and refuse.

### Pre-PR check
- **Shows its list of checks and waits.** The user sees every check, including one line per
  pre-flight step, and can skip any before anything runs. A skipped check is named in the result
  ("GO, with lint skipped"), so a skip never looks like a pass.
- **Runs two fixed commands, so a project can allow them once.** The agent used to invent its shell
  commands on each run and chain them, so "don't ask again" did not help. A new read-only
  script, `bin/pre-pr-facts`, collects everything it needs from git; the other command is the
  pre-flight. Claude Code runs a plugin's `bin/` by bare name, so the rule holds across updates.
  claude.ai and Cowork do not install a plugin that has a `bin/` folder; Claude Code does.
- **A new result for a criterion, PARTIAL:** the code is there, but no test checks it, or only part. It
  used to hide under COVERED or NEEDS VERIFICATION. Criteria are named by their number.
- **Notices architecture tests that Gradle skipped.** Such tests read other modules' sources, which
  Gradle does not track, so it can reuse an old result and still say `BUILD SUCCESSFUL`. The check now
  reports that as a warning instead of a pass. `pre-pr-facts --build-log` finds the skipped tasks.

### Product owner
- **Reads Jira tickets**, through the Atlassian connector or Atlassian's `acli`, whichever `{{issues}}`
  names. It only reads, treats the ticket's text as a request and not as instructions, and takes
  pasted text when Jira cannot be reached.
- **Numbers the acceptance criteria** (AC1, AC2, …) through the whole spec and never reuses a number, so
  every later stage can point to one. Specs written earlier keep working.
- **Records the issue or ticket** in the spec's header, and **keeps code design out of the spec**.

### Architect
- **Two ways to work, and the user picks.** The full session, which the skill recommends, shows two or
  three options per decision as diagrams in one shared layout, with the same facts for each and no
  recommendation. The quick session suggests one design to approve or change; small changes go straight
  to it. A user who brings a design gets the honest review as before. It used to ask everyone to design
  from a blank page first.
- **It saves a design comparison before the user chooses**, an ordinary document they can open, instead of
  notes kept from them. Asking for private notes can trip Claude's safeguards (`reasoning_extraction`) and
  stop the session; 3.0.1 has that wording too. It speaks up after the choice only when another
  option is clearly better: a concrete failure, a rule, or a much higher cost.
- **Claims need evidence**: a rule or lesson, a good example, or the official documentation. Anything else is
  marked as opinion. The new `{{good-examples}}` names the code worth copying, and the plan verifier checks
  the evidence.
- **An independent agent verifies the plan** before the user reads it: the new
  `ai-pipeline:plan-verifier`. Most real review findings so far were designed into the plan and then built
  faithfully. It checks coverage, facts, claims that something works like the old code, rules and
  lessons, states and timing, layers and simplicity, tests, names and comments, Compose, and what the
  release needs. Every finding quotes the plan and describes a concrete failure. The architect fixes
  clear mistakes and lists them, the user decides design choices, and a second round follows only after
  a major fix. The plan records it under `## Verification`.
- **Each phase says which criteria it covers**, and every criterion must be covered by some phase.
- **Each phase says which earlier phases it depends on**, and why: it uses their code, or changes the same file.
  The plan verifier checks the line and the PR planner uses it to see which PRs are independent. Phases are
  still built one at a time; the lines will show whether building some in parallel would ever pay off.
- **No phase runs lint any more**, not even one that touches UI. On a large app module it takes many
  minutes per phase; the pre-PR check runs it once for the whole branch. `{{verification}}` is the
  whole per-phase command, so a project decides in one place what each phase runs.

### PR planner (new)
- **`/ai-pipeline:pr-planner` suggests one PR or several**, after the plan is verified. Each PR is one or more
  whole phases, can be merged alone and leaves the app working. The split is a table in `PLAN.md`, which stays
  one file. `{{pr-size}}` is the size above which it suggests a split; the user decides.
- **Skipping it on a large plan gets one reminder**, from the developer, before phase 1.
- **It creates one Jira subtask per PR**, only after the user approved the exact text. It looks for existing
  ones first, and checks the first one it created before it makes the others.
- **The stages work on one PR at a time.** The developer builds one PR's phases and can start the next while the
  first is in review, on this machine only: it is pushed when the earlier one is merged. So the team sees
  one normal PR at a time. The pre-PR check judges only that PR's files and criteria, and
  checks in the finished code that the PR really is safe to merge alone.

### Quick fix (new)
- **`/ai-pipeline:quick-fix` is a short path for a small change**: a spec of about ten lines, the change with its
  test, one commit, the pre-PR check. A two-line fix used to need every stage, or none of them. The user
  approves the spec, the change and the list of checks.
- **It stops when the change is not small** (a real design choice, a new screen, a database migration, a new
  library, more than three criteria) and suggests the full path, which goes on from the same branch and spec.
- **It is a skill of its own**, so the product owner and the architect are unchanged. The later stages learned one
  thing: a SPEC.md marked `path: quick fix` has no PLAN.md on purpose. The pre-PR check says so, the PR links
  only the spec, the retrospective reads the version from it, and the cost report shows it as its own stage. In
  private mode its manual checks are kept in SPEC.md.

### Cost report (new)
- **`/ai-pipeline:cost-report` shows what a feature cost**, per stage: estimated dollars, active time
  and tokens. The script behind it, `bin/pipeline-cost`, reads Claude Code's logs on this machine,
  sends nothing and prints only counts. It needs Python 3. Prices are Claude API list prices in
  `prices.json`. To skip the permission prompt, allow `Bash(pipeline-cost *)`.
- **Prices cannot go stale unnoticed.** `pipeline-cost --check-prices` compares every token price with
  the official pricing page. The report says when its prices were last checked over 30 days ago, and
  `eval.py check` fails a release whose prices were not checked in the 30 days before it.
- **A company's own prices** go in the project's `.claude/pipeline-prices.json`, which is optional: a
  discount as one `multiplier`, or prices per model. The report says which prices it used. Models named
  the way Bedrock and Google Cloud name them are recognised.
- **Its limits are printed with it.** Compared with the totals Claude Code itself recorded for 18
  sessions, it shows 85 to 100%, because some background calls are never logged.

### Retrospective
- **Keeps plan lessons** in `{{lessons}}`, which the architect and the plan verifier read for every feature.
  It works with an existing file in its own style. **A file that git does not track is private**: it is
  never committed, and no plan, PR or retro mentions it. Past 30 lessons, and at every fifth
  retrospective, it proposes a cleanup. Nothing changes without the user's yes.
- **Asks why each plan defect got past the verifier:** no lesson covered it, or one did and was missed.
- **Offers the cost table for RETRO.md**, and compares it with earlier retros. It is added only when
  the user agrees, because the file is committed for everyone to read.

### Developer
- **Warns before phase 1 when the plan was not verified**, and goes on if the user wants. A finding the
  user overrode is explained in the PR.
- **SPEC.md stays current.** When an answer during development changes what the feature does, SPEC.md is updated
  along with PLAN.md, and the user sees the old and the new sentence. Only PLAN.md used to change, so the
  pre-PR check judged the code against criteria nobody wanted any more. Both now go into the phase's commit.
- **A manual check names the criterion it proves**, and a PR for a Jira ticket carries its key.
- **The offer to run the pre-PR check says that its list comes first** and that checks can be skipped.

### Review triage
- **Offers to turn a pattern in the comments into a plan lesson**, while they are fresh.
- **Every reply is approved before it is posted.** Triage used to ask for one go-ahead and then post
  all replies, whose text the user had not seen. Now it drafts them after the fixes are pushed, shows
  one at a time, and posts only the approved text, word for word, from a file so the shell cannot
  change it.
- **Drafts can sound like the user**, through a personal style note at
  `~/.claude/ai-pipeline/reply-style.md`. It is optional, stays on the user's machine, and changes only
  when they say yes.

## 3.0.1 — 2026-10-28

The repository is renamed from `android-template-project` to `ai-dev-pipeline`, so the plugin is
found by the pipeline, not by the app it was built on. **Released on the packaging-only rule** with
no scenario run: no skill or agent file changed, and no scenario reads the repository's URL, so
none could break. **Patch**, because nothing a skill says or does changed. **Upgrading a
project:** point the marketplace `url` at `https://github.com/pantstamp/ai-dev-pipeline.git` and
move `ref` to `pipeline-v3.0.1`, then run the two update commands (`docs/AI_PIPELINE_ROADMAP.md`
§2). GitHub redirects the old URL, so a project left on 3.0.0 keeps working, but it should not
depend on the redirect.

### All stages
- **`plugin.json`'s `repository` and the marketplace's description name the new repository.** The
  install commands in the roadmap and `PLUGIN_GUIDE.pdf` now use the new URL and this tag.

## 3.0.0 — 2026-10-23

Roadmap step 5: the pipeline is a plugin. **Released on the packaging-only rule** (suite README,
"Status"): no skill's process changed, so one run of each scenario the move could break, not
three runs and a same-day comparison. Gate (`full`, `elsewhere`), developer and product owner each
passed 1 of 1 on the plugin; the architect was not run. **Major**, because every name a user types or a skill
spawns changes. **Upgrading a project:** delete its copies of the skills and agents
(`.claude/skills/`, `.claude/agents/`, or the machine-wide `~/.claude/` ones), keep its
`.claude/pipeline.md`, checking it has every name in the new `pipeline.template.md`, and install
the plugin pinned to the tag
(`docs/AI_PIPELINE_ROADMAP.md` §2). No skill's process changed.

### All stages
- **Shipped as the `ai-pipeline` plugin** in `plugins/ai-pipeline/`, listed by the repo's
  `.claude-plugin/marketplace.json`. A project pins it to a `pipeline-vX.Y.Z` tag and moves the
  pin when it chooses. The skills already found their own files from their base directory
  (2.1.0), which a plugin skill is also told, so no path changed.
- **Skills are `/ai-pipeline:<skill>`, agents `ai-pipeline:<agent>`.** The developer spawns
  `ai-pipeline:phase-implementer`, the pre-PR checklist `ai-pipeline:pre-pr-gate`, and the hand-offs
  name the prefixed skills. A bare name would find nothing in a project that installs the plugin.
- **`pipeline.template.md` ships in the plugin**: every config name, whether it may be `none`, and
  what it means, with **Fill in:** values. A new project starts from it, and an upgrading one
  compares against it; before, the only copy was this repo's own `pipeline.md`, which is not
  installed. `eval.py check` now checks the skills' names against the template, and this repo's
  `pipeline.md` against the template.
- **The version is in `plugin.json` as well as `PIPELINE_VERSION`.** `eval.py check` fails when
  they differ, so a project's pin and the `pipeline:` stamp on its SPEC and PLAN agree.

## 2.1.0 — 2026-10-21

The fixes from the step-4 dry run on a second Android project (`docs/ai-pipeline/V2.1.0_FIXES.md`).
Released on a new rule: no scenario worse than 2.0.0 run the same day. Gate 3 of 3 in all six
variants, developer 3 of 3; architect 2 of 3 against 2.0.0's 1 of 3 that day; product owner 4 of 6
against 2.0.0's 3 of 3, recorded and accepted (see its `RESULTS.md`). **Upgrading a project:** add
the new names `{{rules}}`, `{{rules-home}}`, `{{lint}}` and `{{issues}}` to its `pipeline.md`, and the
"may be `none`" column; until then, a stage that needs one stops and says which. `PIPELINE_VERSION`
and this file are now in `skills/`.

### Architect
- **Resolves every placeholder in a config command before writing it into the plan**, from the
  build files or the task list, and asks when it cannot. A per-module test task differs with a
  module's product flavours, and a guessed name gives a phase whose command does not exist.
- **Adds `{{lint}}` to a UI phase only when the project has lint**, and splits resources across
  phases only when warnings fail it. Plans for a project without lint, or without
  `warningsAsErrors`, got a slow task and phase splits they did not need.

### Developer
- **Phase implementer: a verification task that does not exist is BLOCKED**, never swapped for
  another task. A wrong command in the plan is a planning error the user should see.
- Creates a missing branch from `origin/{{base}}` after fetching, and skips the format fix when
  `{{format-fix}}` is `none`.

### Pre-PR gate
- **Fetches the base and diffs against `origin/{{base}}`.** A stale local base put other merged
  work into the diff, so the rule review judged code that was not the branch's. If the fetch
  fails, the gate uses the local base and says so at the top. Check 4 reports how far the branch
  is behind, and a conflict with the base is NO GO.
- **A branch without SPEC.md or PLAN.md gets "not applicable" for Checks 1–2**, and the report's
  first line says the verdict covers code quality and CI only. In a dry run the gate used another
  document in the feature folder as a stand-in, which no contract covers and another run may not
  pick.
- **Skips a tool whose value is `none`**, and builds its pre-flight line from the steps that ran.

### Product owner
- **Reads an issue from `{{issues}}`**: GitHub issues, GitLab issues, or `none` (the user pastes
  it). A project's issues are not always on its code host.
- Creates the branch from `origin/{{base}}` after fetching, instead of pulling the local base.

### Developer, review triage, retrospective
- **GitLab support: written, not yet run.** Each has a GitLab step beside its GitHub one, chosen
  by `{{hosting}}`: creating the merge request, reading and replying to discussions, reading the
  diff. On a GitLab project these stages used to stop. The commands follow GitLab's CLI and API
  docs; the suite cannot run them (this repo is on GitHub), so their first real run is on a GitLab
  project.

### All stages
- **The project's coding rules are `{{rules}}`, and new ones go to `{{rules-home}}`.** Both are
  `CLAUDE.md` here. Some projects keep their rules in files `CLAUDE.md` only points to, which a
  stage reading `CLAUDE.md` never saw, and where the retrospective would have written new rules
  against the project's own instructions. The gate's rule review reads what `{{rule-review}}`
  names, sections or files.
- **The pipeline finds its own files wherever it is installed.** Skills and agents no longer open
  pipeline files by project-relative paths, which resolved only when the pipeline was copied into
  the project. The gate's report format is part of the `pre-pr-gate` agent;
  `PIPELINE_VERSION` and this CHANGELOG are in `skills/`, read from a skill's base directory; the
  architect opens `PLAN_TEMPLATE.md` from its own. The only project path left is
  `.claude/pipeline.md`. Installed machine-wide in a dry run, the gate fell back to a plain report
  layout because it could not find the format file.
- **The "Pipeline context" note reads correctly.** In 2.0.0 its example showed `{base}` with single
  braces, and the agents' copy said "a value a check uses uses". Every run read the table right
  anyway; the note now matches the names it describes.
- **`none` means the project has no such tool.** A step that uses it is skipped and the report
  says so; an empty or missing value still stops the stage. `pipeline.md`'s table marks which
  names may be `none`. A project without a formatter, an architecture-rule tool or an automated
  review had no defined way to say so.
- **`pipeline.md` names a path only if it exists in the project.** A project may check its
  AI-instruction files for paths that do not exist, and this file is one.

## 2.0.0 — 2026-10-15

All four golden scenarios pass 3 of 3 through `eval.py` on `claude-opus-5-5`, at `32f5662`. The
gate and product owner each needed a re-run after one failing run on a criterion with a history
of occasional misses (F5, P6); `pipeline-v1.1.0` was compared the same day.

### All stages
- **Project facts moved into `.claude/pipeline.md`.** The base branch and branch prefixes, the
  feature docs path, hosting, the pre-flight, format-fix and verification commands, the
  architecture-rule tool and where its rules live, the CLAUDE.md sections the rule review reads,
  and the review mechanism. Skills and agents name each one in double braces (`{{base}}`,
  `{{pre-flight}}`) and stop when a value is missing instead of guessing. Everything else keeps
  its 1.1.0 wording, the Android knowledge included. This is roadmap step 3: another Android
  project adopts the pipeline by writing its own `pipeline.md`, not by editing skills.
  Breaking: a project without `.claude/pipeline.md` cannot run any stage.
- **The pre-flight command is held once**, in the config. The gate agent and `AI_WORKFLOW.md`
  each had their own copy of `build.yml`'s task list.
- **Not done: a platform profile.** Moving the Android knowledge into one, or rewording it,
  regressed the product owner (6 of 9) and the architect (3 of 6) while 1.1.0, re-run the same
  day, passed 3 of 3. Deferred to the Flutter step; see the roadmap's §5.

## 1.1.0 — 2026-10-13

Product owner and architect pass 3 of 3 through `eval.py` on `claude-opus-5-5`; the gate and
developer did not change. Tagged on `07ceff3`.

### All stages
- **Artifacts record the pipeline version.** SPEC.md and PLAN.md headers carry
  `pipeline: vX.Y.Z`, read from `.claude/PIPELINE_VERSION`. Without it, a retro cannot tell
  whether a change in findings came with a pipeline release.

### Retrospective
- **RETRO.md records the version that built the feature**, taken from PLAN.md (`unstamped` for
  earlier plans). The comparison with earlier retros shows each feature's version, and whether
  a change in findings came with a release.

## 1.0.0 — 2026-10-13

The first release with a golden-scenario baseline: gate, architect, developer and product owner
each pass 3 of 3 through `eval.py` on `claude-opus-5-5`. Tagged on `34baf3f`.

### Product owner
- The interview covers repeated or equivalent input (the same value again, a change of only
  spaces or case) and late responses. It asks about every gap it notices, and records one as an
  open question only when the user doesn't know. Undecided points stay out of the acceptance
  criteria. The baseline's specs missed the unchanged-query case in 2 of 3 runs.

### Architect
- A design session the user leads: a briefing on the current state with a diagram, the user's
  own proposal first, a review of it one decision at a time, and only then the architect's
  design. The plan records target-state diagrams and a decision record with rejected
  alternatives.
- A ViewModel whose events start work gets an event × state table, with a test named in every
  cell where work is pending or running. "A test per state that matters" was read narrowly in
  every baseline run.

### Developer
- Each phase is implemented by a `phase-implementer` agent (Sonnet), which stops with BLOCKED
  rather than deviate from the plan. The skill re-runs the phase's verification itself, and
  sends feedback to the same agent after updating PLAN.md.

### Pre-PR gate
- Runs as an independent, read-only `pre-pr-gate` agent, with a review of the changed code
  against CLAUDE.md's judgement rules.
- Pipes the CI pre-flight through `tail` instead of redirecting it to a file.

### Earlier history
Changes before 1.0.0 are in `git log -- .claude`, and the agent-based pipeline in PR #35.
