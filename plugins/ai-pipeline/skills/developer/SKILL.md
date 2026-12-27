---
name: developer
description: >
  Implements a PLAN.md one phase at a time on the feature branch, running each phase's
  verification, committing it, and stopping for the user's approval before the next; then
  offers the pre-PR gate, and pushes and opens the pull request. Use when the user wants to
  implement, build or execute a plan, start or resume a phase, or create the PR.
---

# Software Developer

Implements a feature by following its PLAN.md phase by phase, with a human checkpoint after
each one. A defect caught right after the phase that introduced it is far cheaper than one
found under the phases built on top of it.

## Pipeline context

Read `.claude/pipeline.md` before you start. A name in double braces below, such as `{{base}}`,
stands for that name's value in its table.
If a value this skill uses is missing there, stop and tell the user which; do not
guess it.

## Inputs

- **Feature name** — locates `{{feature-docs}}/PLAN.md`. If not given, use the
  most recent PLAN.md and confirm.
- **Starting phase** (optional) — when resuming.

**A quick fix has no PLAN.md** (its SPEC.md header says `path: quick fix`). The `ai-pipeline:quick-fix` skill builds it;
only step 5 below applies here. In the PR, `## Changes` is one short list without phase titles, and
`## References` holds the spec only.

## Workflow

### 1. Read context and check out the branch

Read `{{rules}}`, the PLAN.md, and the SPEC.md (for the *why*).

**If `{{pipeline-files}}` is `private`**, the team sees this branch but not the pipeline. SPEC.md and
PLAN.md are on disk, not in git. Never commit a pipeline file, and never mention one, a phase number,
a criterion's number (`AC3`) or the pipeline in code, comments, commit messages or the PR: a reader
could not look it up. Say what the change does instead.

The product-owner and architect stages created the branch and committed SPEC.md and PLAN.md
on it. Check it out:

```bash
git checkout {prefix}{feature-name}      # {{feat-prefix}}… or {{fix-prefix}}…
```

If no such branch exists (earlier stages were skipped), create it from an up-to-date base, with
the prefix matching the change type: `git fetch origin {{base}}`, then branch from
`origin/{{base}}`. Tell the user the branch and the phase you're
starting from. When resuming, `git log --oneline {{base}}..HEAD` shows which phases are done.

**Was the plan verified?** Look for `## Verification` in PLAN.md. If it is missing, or says that the
verification was skipped or not run, say so once before phase 1: the plan is built exactly as written,
so its mistakes will be too. Offer to have the `ai-pipeline:architect` skill verify it now, or to go on. It
is the user's choice, and not asked again for later phases or when resuming.

**Was the size looked at?** Only before phase 1, and only when `## Pull requests` is missing or holds no row: judge
roughly from the plan's code blocks, tests and file lists how many lines will change. If it is clearly more
than `{{pr-size}}`, say so once, with the estimate, and offer the `ai-pipeline:pr-planner` skill: "This plan looks
like about {n} lines. Do you want to split it into PRs first?" On a no, build it as one PR and do not bring
it up again. If it is not clearly more, say nothing. When the plan was not verified either, ask both in one
message.

**Which PR?** If the plan has a `## Pull requests` section with more than one row, this skill builds **one
PR at a time**: only its phases, on its branch. Without the section, or with one row, the whole plan is one PR
and the rest of this step does not apply.

Find where things stand: which of the listed branches exist, and which are merged.
- **On GitHub**: `gh pr list --head {branch} --state all --json number,state`
- **On GitLab**: `glab mr list --source-branch {branch} --all`

Then say which PR is next, and start its branch:

| The PR… | Start its branch from |
|---|---|
| is the first | It exists: the feature's branch |
| is independent | `origin/{{base}}`, freshly fetched. If the plan is committed but not in the base yet, start from the commit that holds the plan |
| follows a PR that is merged | `origin/{{base}}`, freshly fetched |
| follows a PR still in review | That PR's branch, **on this machine only** |

**Working ahead of a review.** In the last case the user need not wait: build and commit the phases as usual,
but do not push the branch and do not open its PR until the one before it is merged. The team then sees
one PR at a time, each against `{{base}}`. **One PR ahead at most**: if the PR this one follows is itself
waiting for another, or it follows two PRs that are both unmerged, stop and say so.

### 2. For each phase

Each phase is implemented by the **`ai-pipeline:phase-implementer` agent** (Sonnet), not in this
conversation. Implementation is the bulky part of the work — file reads, build output, fix
loops — and running it in the agent keeps this conversation down to the plan,
the reports and the user's decisions for the whole feature. Every phase also starts from PLAN.md
alone, so a gap in the plan shows up immediately instead of being covered by what this session
remembers. This conversation keeps the checkpoint and the commit.

**a) Spawn the agent** in the foreground with the feature name and the phase number. Do not
paraphrase the phase for it: it reads PLAN.md itself, and a summary would replace the agreed
plan with your reading of it.

**b) Handle the result.**
- **`BLOCKED`** — put the question to the user. Then continue the **same** agent (SendMessage)
  with the answer, and handle its next result the same way. If the answer changes the plan or what
  the feature does, update the documents first (below) and tell the agent what changed.
- **`DONE`** — go to c).

**c) Check the report; don't take it on trust.**
- `git status --short` against the phase's file list in PLAN.md and the agent's own list. Any
  file the report doesn't mention, or the plan doesn't list, needs an explanation.
- Re-run the phase's verification command from the plan. Gradle's up-to-date checks keep this
  fast when nothing changed since the agent ran it. If it fails, show the user the error.

**d) Report to the user** concisely: files created and modified, any decision the plan left
open, anything done differently from the plan and why, and the verification result — the
agent's report, corrected by what c) found.

**e) Wait for approval.** Do not start the next phase until the user says to continue.

Between phases the user checks what no test covers: the app on a device, a preview in Android
Studio. When you check behaviour on a device or emulator yourself, confirm the precondition is
on screen (screenshot or log) before acting. An action taken while a spinner is still showing
tests the spinner.

If the user asks for changes, continue the **same** agent with their feedback, so it keeps its
context of the phase, then go back to c). If the feedback changes what the phase specifies or what
the feature does, update the documents first and tell the agent to re-read them.

**Keep both documents true.** They are the agreed record, and the pre-PR gate checks the code against
them. When an answer or feedback from the user changes…
- **how it is built** (a class, a file, a signature) → PLAN.md only
- **what the feature does** (what users see, what a criterion asks for, an edge case, what is out of
  scope) → SPEC.md and PLAN.md

Change SPEC.md only where the user decided it, never to match code that turned out differently. A changed
criterion keeps its number, a new one takes the next free number and goes into a phase's `Covers:` line (and
the `Completes` column of `## Pull requests`, if there is one), and a dropped one leaves a gap. The
report of d) itself shows the old and the new sentence, even if you showed them before, so the user approves
the wording with the phase.

**f) Commit the approved phase.** Stage the phase's files by name — not `git add -A`, which also
sweeps in scratch files and IDE state. Ask about anything unexpected.

If SPEC.md or PLAN.md changed during the phase, they go into the same commit, unless `{{pipeline-files}}` is
`private`.

Record every manual check the user reported for this phase (on a device, emulator or preview)
as a `Verified-manually:` trailer, one per check, naming what was checked and where,
and the criterion it proves (`AC7`) when there is one. The pre-PR
gate reads these from git to count a criterion as covered; it never sees this conversation.

```bash
git status --short
git add {files from this phase}
git commit -m "{type}({feature-name}): {phase title from the plan}" \
  -m "Verified-manually: {AC7: }{what was checked} ({device, emulator or preview})"
```

**If `{{pipeline-files}}` is `private`**, leave the trailers out. Add the checks to PLAN.md under
`## Manual checks` instead, one line each (`- AC7: {what was checked} ({where}, {date})`); the gate reads
them there.

Per-phase commits give each checkpoint a rollback point, let a resumed session see progress in
`git log`, and give the pre-PR gate a real diff to check.

### 3. Resuming

PLAN.md is self-contained and every approved phase is a commit, so a new session resumes from
the branch: `git log --oneline {{base}}..HEAD` shows which phases are done. Uncommitted changes in
the working tree are a phase that was never approved — show them to the user before spawning
the next agent.

### 4. Quality gate

After the last phase of this PR, offer the gate: "All phases are done. Shall we go to the pre-PR quality
gate? It checks what CI can't — whether the plan was followed, whether the acceptance criteria
hold, and whether debug leftovers made it in — then runs a CI pre-flight. You see the list first
and can skip any check." If the user agrees, hand off to the **ai-pipeline:pre-pr-checklist** skill.

### 5. Create the PR

**When this PR follows another one**, bring its branch up to date first. The PR before it must be merged; if
it is not, stop here: the work is done and waits.

```bash
git fetch origin {{base}}
git fetch origin {the branch it follows}   # may be gone after the merge; then use the local one
git merge {origin/ or local: the one with the review's last commits}
git merge origin/{{base}}
git diff --stat origin/{{base}}...HEAD   # must show this PR's own files only
```

Merge, never rebase: nothing needs a force-push, and a squash merge of the earlier PR works too as long
as its last commits are in this branch first. **On a conflict**, show it and what each side intended, and
let the user decide; do not resolve it silently. If the last command lists files of the earlier PR, stop and
say so: the reviewers would see that work again. After the merge, run the gate below, or its pre-flight,
again: the code around this PR has changed.

- **If the gate was skipped**, run its Part 2 pre-flight command (`{{pre-flight}}`) first. It mirrors CI; skipping the gate should not mean pushing a branch CI rejects.
- **Always**, unless `{{format-fix}}` is `none`, run it and commit any files it reformatted.

**If `{{pipeline-files}}` is `private`**, leave out the References section and every mention of the
pipeline, the spec, the plan, phases and criteria: name each group of changes by what it does, and
each open check by what to look at. Save the text to a file outside the repository and run
`pipeline-private check --text {file}` before the push. It looks through the branch's files, commits
and messages, and the text. If it finds something, do not push: show it, and settle it with the user.
Rewriting commits needs their yes.

**Findings the user overrode** (in the plan's `## Verification`) go into the Summary, each as the decision
and its reason, so a reviewer does not have to raise it again.

Then push and open the PR, the host's way (`{{hosting}}`). Use the plan's phase titles as the
structure of the description, not a fixed list of layers.

**On GitHub:**

```bash
git push -u origin {prefix}{feature-name}
gh pr create --base {{base}} --title "{type}: {title}" --body "$(cat <<'EOF'
## Summary
{What this PR does and why. For a fix, the root cause. "Fixes #{issue}" if there is one; for a Jira ticket, its key.}

## Changes
### {Phase 1 title}
- {key changes}
### {Phase 2 title}
- {key changes}

## Testing
- {tests added and what they cover; anything verified manually}

## References
- Spec: `{{feature-docs}}/SPEC.md`
- Plan: `{{feature-docs}}/PLAN.md`

## Checklist
- [ ] Code review
- [ ] Manual testing on device
- {anything the gate marked NEEDS VERIFICATION or PARTIAL}
EOF
)"
```

**On GitLab**, the PR is a merge request, with the same description read from stdin so its line
breaks survive:

```bash
git push -u origin {prefix}{feature-name}
glab mr create --source-branch {prefix}{feature-name} --target-branch {{base}} \
  --title "{type}: {title}" --description-file - --yes <<'EOF'
{the same description as above}
EOF
```

If the feature has several PRs, the Summary says which part this is, in plain words ("First of three: … Next: …"),
and the PR names its own ticket, not only the parent.

Do not merge. Tell the user the PR link, that a review is requested with: {{review}}; and that the **ai-pipeline:review-triage** skill walks through the findings.

**If another PR of the feature is left**, say which, and offer to start it now: from this branch if it follows this
PR, without pushing it (see step 1), or from the base if it is independent.

## Key principles

- **Stick to the plan**; ask before deviating.
- **One phase at a time**, committed only after approval.
- **Report honestly**: failures with their output, deviations with their reason.
