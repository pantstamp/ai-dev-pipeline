---
name: pr-planner
description: >
  Reads a finished PLAN.md and suggests whether to ship it as one pull request or several, each small
  enough to review and safe to merge alone; records the agreed split in PLAN.md and, after the user
  approves the exact text, creates one Jira subtask per PR. Use after the architect, or when the user
  asks to split a feature, a plan or a ticket into PRs, merge requests or subtasks.
---

# PR Planner

A large PR gets a shallow review. This decides, before any code exists, how the work reaches the
reviewers. It changes how the plan is delivered, never what it builds.

## Pipeline context

Read `.claude/pipeline.md` before you start. A name in double braces below, such as `{{base}}`,
stands for that name's value in its table.
If a value this skill uses is missing there, stop and tell the user which; do not
guess it.

## Inputs

- **Feature name** — locates `{{feature-docs}}/PLAN.md` and `SPEC.md`. If not given, use the
  most recent PLAN.md and confirm.

## Workflow

### 1. Estimate the size

For each phase, estimate the changed lines, tests included: count the plan's code blocks, and add what it
only describes, from similar files in the project. These are guesses, so round them, and say so.

### 2. One PR or several?

**Suggest one PR** when the whole is around `{{pr-size}}` lines or less and a reviewer would judge it as
one thing. Then say so in two sentences with the estimate, and go to step 3: do not present a split
nobody needs.

**Suggest a split** when it is clearly larger, or when it mixes things a reviewer would judge
separately, such as a data change and a new screen. Rules for a split:

- **A PR is one or more whole phases**, in the plan's order.
- **Each PR can be merged alone and leaves the app working.** Say how for each one that adds something
  users cannot use yet: nothing leads to it until the last PR, or it is behind a flag. If neither
  works, those phases belong together.
- **The decisions others build on come first**: interfaces, data models, a migration. A late objection
  there is the expensive one.
- **As few as possible.** Two PRs of 450 lines beat four of 225. More than four usually means the ticket is
  too large: say so.
- **A phase that is too large on its own** stays whole here. Say so, and offer to have the
  `ai-pipeline:architect` skill cut the phase, or to accept the size with the reason.

For each PR after the first, decide what it needs. Start from the `Depends on:` lines of its phases (an older plan
has none: judge from the code it describes):
- **Follows PR {n}** — it uses something that PR builds
- **Independent** — it needs nothing from the others, so both can be in review at the same time. If the only
  link is a shared file, say so: they can be, but the second to merge may have a small conflict

Show the suggestion as a table: PR, what it delivers in plain words, phases, criteria it completes, about how
many lines, and what it follows. Then one line on the alternative you considered (one PR, or a different
cut) and what it would cost. Ask: agree, or change it? The user decides, also against the size.

### 3. Record it in PLAN.md

Write the section `## Pull requests` after the phases:

```markdown
## Pull requests

| PR | Delivers | Phases | Completes | Branch | Follows | Ticket |
|---|---|---|---|---|---|---|
| 1 | {in plain words} | 1, 2 | AC1, AC4 | `{prefix}{feature-name}` | — | {SHOP-43, or —} |
| 2 | {in plain words} | 3 | AC2 | `{prefix}{feature-name}--{part}` | PR 1 | {SHOP-44, or —} |

{Per PR: why it is safe to merge alone, as something the code can show ("no navigation leads to the
screen", "`searchEnabled` is false"): the pre-PR check verifies it. For a PR over the size: why it is not
smaller.}
```

- **Every phase is in exactly one PR, and every criterion is completed by exactly one**: the PR after which
  it holds. Earlier work for it is groundwork. Check both before you save.
- PR 1 uses the branch that exists already. The others add two dashes and a short word, so every stage can
  still tell the feature's name from the branch. Do not create them now.
- For one PR, write one row.

Commit it, unless `{{pipeline-files}}` is `private`:

```bash
git add {{feature-docs}}/PLAN.md
git commit -m "docs({feature-name}): plan the pull requests"
```

### 4. Jira subtasks

Only when the split has two or more PRs, `{{issues}}` is Jira, and SPEC.md names a ticket (`issue:`).
Otherwise skip this step without a word, or, with another tracker, offer the text below for the user to
paste.

**This writes to a place the whole team sees, so nothing is created before the user approved the exact
text.**

1. **Look first.** Search the ticket's subtasks (`parent = {KEY}`). If one already covers a PR, use it and
   do not change it. Create only what is missing. If the ticket is itself a subtask, it cannot have any:
   say so and stop here.
2. **Show every subtask in full**, as it would be created, one block each:

   ```
   Title: {what it delivers, as a teammate would say it}

   {One or two sentences: the goal, and why it is its own piece.}

   Done when:
   - {what will be true, from the criteria it completes}

   Not in this one:
   - {what a reader would expect here, and where it comes instead}

   {After: {title of the subtask it follows}}
   ```

   **Short enough to be read: eight "Done when" lines at most.** Group criteria that belong together into one
   line ("Search keeps its query and results after rotation, a tab switch and process death") and lose
   none: say in the chat which criteria each line stands for.

   Write for someone who has not seen the plan. If `{{pipeline-files}}` is `private`, no mention of
   the pipeline, the plan, a phase or a criterion's number.
3. **Ask**: create these {n} subtasks under {KEY}? An approval covers this text only; after an edit, show
   it again.
4. **Create one, and check it**: read it back, and see that it is under {KEY} and says what was approved.
   Only then create the others. If it landed anywhere else, stop, show it, and let the user decide.
   Never delete or move a ticket yourself.
   - **On Jira (Atlassian connector)**: its tools carry the server's name in front. Get the project's issue
     types with the one ending in `listJiraProjectIssueTypesMetadata` (older versions:
     `getJiraProjectIssueTypesMetadata`) and take the subtask type by its own name; projects rename it. Create
     with `createJiraIssue`, setting the parent the way that tool's own description says. Search with
     `searchJiraIssuesUsingJql`.
   - **On Jira (acli)**: write the text to a file outside the repository, then
     `acli jira workitem create --project {PROJECT} --type "{subtask type}" --parent {KEY} --summary "{title}" --description-file {file} --json`.
     Take the type's name from an existing subtask in the project
     (`acli jira workitem search --jql "project = {PROJECT} AND issuetype in subTaskIssueTypes()" --limit 1 --json`);
     if there is none, ask the user. Search with `acli jira workitem search --jql "parent = {KEY}" --json`.
5. Put the keys in the `Ticket` column, and save as in step 3.

If creating fails, say why and leave the text for the user to paste. Do not try other project settings
to make it work.

### 5. Hand over

Tell the user which PR comes first, and that the `ai-pipeline:developer` skill builds one PR at a time and
can start on the next while the first is in review.
