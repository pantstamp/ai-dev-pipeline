---
name: quick-fix
description: >
  Takes a small change through a short path: a SPEC.md of about ten lines, the change with its test,
  one commit after the user's approval, then the pre-PR check. No PLAN.md, no phases. Stops and
  suggests the full path when the change turns out to be bigger. Use when the user asks for a quick
  fix, the light or short path, or a small change without the full pipeline.
---

# Quick Fix

A two-line fix should not need every stage. This keeps the three parts that catch the most: agreeing
what will change, the user looking at the change, and the independent check before the PR.

## Pipeline context

Read `.claude/pipeline.md` before you start. A name in double braces below, such as `{{base}}`,
stands for that name's value in its table.
If a value this skill uses is missing there, stop and tell the user which; do not
guess it.

## Inputs

- **What to change**: free-form text, or an issue from `{{issues}}`
- **Name** and **type** (`feat` or `fix`): infer both and show them with the spec, not as a question
  of their own

## When it is not small

This path has no design stage, so it cannot take a change that needs one. Any of these means the full
path:

- a design choice that a good developer could make in two ways, with different results
- a new screen
- a database migration
- a new library or module
- more than three criteria

Check it twice: after reading the code, before you write the spec, and again whenever building shows
something new. When one applies, **stop, say which one and what showed it, and suggest the full path**:
the `ai-pipeline:product-owner` skill if behaviour is still unclear, otherwise the `ai-pipeline:architect`
skill. The user decides. If they go to the full path, the branch and SPEC.md stay: remove the
`path: quick fix` line from the spec and, unless `{{pipeline-files}}` is `private`, commit that. Ask
what to do with code that is not committed yet; never discard it yourself. If they stay here, go on
and do not raise the same point again.

## Workflow

### 1. Branch and read

Read `{{rules}}`. Then follow two parts of the product owner's skill, in
`<base directory>/../product-owner/SKILL.md`: its step 1, which sets up the branch (and, in private
mode, hides the pipeline's files), and, if the input is an issue, how its step 2 reads one. Leave out the
rest of that skill, the interview too.

Read the code the change touches. **For a bug, find the cause in the code**; an issue's own explanation
is a claim to check. If you cannot find the cause, say so and stop: a fix without a cause is a guess.

If the branch already has a SPEC.md with `path: quick fix`, this is a resumed quick fix: go on from what
is committed, and show the user any uncommitted change first.

### 2. A short spec

Ask only what the code and the request leave open, in one message. If nothing is open, ask nothing.

Show the spec, about ten lines, with the files you expect to change under it (in the message, not in
the spec):

```markdown
# Fix: {Name}

pipeline: v{X.Y.Z}
path: quick fix

issue: {#123 or PROJ-123; leave the line out if there is none}

## Overview
{What is wrong or missing, and for a bug the cause found in the code. Two or three sentences.}

## Acceptance Criteria
- [ ] **AC1** — {observable and checkable}

## Out of Scope
{What this does not change. Leave the section out if there is nothing to say.}
```

For a `feat` change the title starts with `Feature:`. `pipeline:` is the version in `PIPELINE_VERSION`, in
the folder above this skill's base directory (`<base directory>/../PIPELINE_VERSION`).

**Wait for the user's yes.** Then save it to `{{feature-docs}}/SPEC.md` and commit it, unless
`{{pipeline-files}}` is `private`: then it stays on disk, uncommitted.

```bash
git add {{feature-docs}}/SPEC.md
git commit -m "docs({name}): add spec"
```

### 3. Build

Make the change in this conversation, and nothing beyond the spec: no cleanup, no "while I'm here". A
problem you notice nearby goes into your report. Follow `{{rules}}`.

**Every criterion gets a test that fails without the change.** For a bug, write the test first and see it
fail. If a test cannot check a criterion (a colour, how something feels), say so and say what the user
should look at instead.

Run `{{verification}}`, with its placeholders resolved from the project's build files. If it fails, fix the
cause.

### 4. Show it and wait

Show the diff, the test that failed before and passes now, the result of the verification, and what the
user should check by hand. Then **wait for approval**; apply any change they ask for and show it again. If
the change alters what a criterion asks for, update SPEC.md first.

Commit the approved change, with the files named one by one and never `git add -A`:

```bash
git status --short
git add {files of this change} {{feature-docs}}/SPEC.md
git commit -m "{type}({name}): {what changed}" \
  -m "Verified-manually: {AC1: }{what the user checked} ({device, emulator or preview})"
```

One `Verified-manually:` trailer per check the user says they did, and none if they did none: the pre-PR
check counts these as proof.

**If `{{pipeline-files}}` is `private`**, leave SPEC.md and the trailers out of the commit. Add the checks to
SPEC.md under `## Manual checks`, one line each (`- AC1: {what was checked} ({where}, {date})`), and
mention no pipeline file and no criterion's number in code, comments or the commit message.

### 5. Check and PR

Offer the pre-PR check: "The change is committed. Shall we run the pre-PR check? You see the list first and can
skip any check." On a yes, hand off to the `ai-pipeline:pre-pr-checklist` skill. The PR comes after it, by
step 5 of the `ai-pipeline:developer` skill, which says what is different for a quick fix.

## Key principles

- **Small stays small**: the moment it is not, say so.
- **The user approves three things**: the spec, the change and the checks to run.
- **Report honestly**: failures with their output, and what no test covers.
