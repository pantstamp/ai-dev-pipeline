---
name: pre-pr-checklist
description: >
  Runs a pre-PR quality gate on a feature branch: checks that the PLAN.md was followed, that
  each SPEC.md acceptance criterion is covered, that no debug leftovers or TODOs are in the
  diff, and that the changed code follows the project's written judgement rules, then runs a local mirror
  of CI and reports GO, CONDITIONAL GO or NO GO. Shows its list of checks first, lets the user skip
  any, and starts only when they approve. Use when the user asks whether a branch is
  ready for a PR, or for a pre-PR check, quality gate or final check.
---

# Pre-PR Quality Gate

CI checks that the code is correct. This gate checks that it is **the code that was agreed**.

The checks themselves run in the **`ai-pipeline:pre-pr-gate` agent**, not in this conversation. The conversation that wrote the code is the one most likely to judge
it generously; the agent starts with no account of what was built and only reads the branch. It
is read-only, so it reports problems and cannot fix its way to GO. This skill runs it, shows
the result, and handles everything that needs the user.

## Pipeline context

Read `.claude/pipeline.md` before you start. A name in double braces below, such as `{{base}}`,
stands for that name's value in its table.
If a value this skill uses is missing there, stop and tell the user which; do not
guess it.

## Inputs

- **Feature name** — locates `{{feature-docs}}/`. If not given, infer it from the
  branch name (`{{feat-prefix}}user-profiles` → `user-profiles`; anything after `--` names one of
  several PRs) and confirm.
- **PR** — only when PLAN.md has a `## Pull requests` section with more than one row: the row whose branch
  this is. If that PR follows one that is not merged yet, compare with that PR's branch.

## Workflow

### 1. Show the checks and wait

Show one numbered list, everything on. Checks 1–5 are always these; after them comes one line per
step of `{{pre-flight}}`, in its order, with what the step does in plain words:

| # | Check | What it looks for |
|---|---|---|
| 1 | Plan coverage | Planned files that are missing, and changed files nobody planned {; for one of several PRs: whether it is really safe to merge alone} |
| 2 | Acceptance criteria | A test or a manual check behind each one |
| 3 | Leftovers | TODOs, debug output, commented-out code |
| 4 | Git state | Untracked files, conflicts, how far behind `{{base}}` the branch is |
| 5 | Rule review | Changes that break written rules the tools cannot check |
| 6… | {one per step of `{{pre-flight}}`} | {what it does} |

If `{{rule-review}}` is `none`, or there is no SPEC.md or PLAN.md, say so on that check's line. A quick fix
(`path: quick fix` in the header of SPEC.md) has no PLAN.md on purpose: write "not applicable, quick fix".

**Permission rules.** Look in the project's `.claude/settings.json` and
`.claude/settings.local.json` for these two under `permissions.allow`, the second with this
project's command filled in:

```json
"Bash(pre-pr-facts *)",
"Bash({{pre-flight}})"
```

If either is in neither file, add a short note under the list: without them Claude Code asks for
permission during the run; show the missing lines, and offer to add them to
`.claude/settings.json`, which is committed, so the whole team gets them. Add them only when the
user says yes to that. If `{{pipeline-files}}` is `private`, offer `.claude/settings.local.json` instead,
which stays on the user's machine. Starting the checks is not that yes. If both are there, say nothing.

Then ask: "Start all of them, or skip some?" and **wait for the answer**, even when the user has
already asked for the check. Any check can be skipped. Skipping a pre-flight step changes the
command, so say that Claude Code may ask for permission once.

### 2. Run the gate

Spawn the `ai-pipeline:pre-pr-gate` agent in the foreground and wait for its report. Give it the feature
name, the `PR:` number and `Compare with:` branch when they apply, and, if the user skipped any,
`Checks to skip:` with their names — nothing else: no summary of
the work, no reason for a skip, no list of what you expect it to find. Its independence is the point.

### 3. Show the report

Show the report as the agent returned it. Don't soften or re-grade it: if you disagree with an
item, say so separately and say why. If checks were skipped, keep them in the result when you repeat
it ("GO, with lint skipped"), never a plain GO.

### 4. Follow up

- **GO** → offer to continue with the developer skill's PR step.
- **CONDITIONAL GO** → list the items. A PR that is not safe to merge alone, partial and unverified criteria and rule review findings need a
  decision from the user, not an automatic fix: take them one at a time, show the code and the
  finding, and ask whether to fix, verify manually, or dismiss. Then fix what was agreed.
  If architecture tests were not run, offer to run the task the report names, with `--rerun` after
  its name. A failure there is a **NO GO**. Suggest the build-file fix as separate work.
- **NO GO** → show the errors and offer fixes within the limits below.

Limits on fixes (skip a tool whose value is `none`; it cannot fail):
- **{{formatter}}** — run `{{format-fix}}`. The only failure that needs no judgment call.
- **{{architecture-rules}}** — fix the code to match the rule. Changing a rule is a conversation
  with the user, not a silent edit.
- **Lint** (`{{lint}}`) — fix the cause. No baseline or suppression without asking.

When the user reports a manual check (on a device, emulator or preview), record it in the next
commit as a `Verified-manually:` trailer, as the developer skill does. The gate reads those
from git. If `{{pipeline-files}}` is `private`, add it to PLAN.md under `## Manual checks` instead, or to
SPEC.md for a quick fix.

### 5. Re-run

Spawn the agent again after fixes, without showing the list again. After a NO GO, re-run the whole
gate. After a CONDITIONAL GO, name the checks to re-run (e.g. "Check 3 and Check 5") — the agent
runs only those. Pass the user's skips again each time, and keep naming them in the result.
