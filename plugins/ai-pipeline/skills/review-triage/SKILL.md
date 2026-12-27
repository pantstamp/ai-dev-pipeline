---
name: review-triage
description: >
  Walks through a pull request's inline review comments one at a time, showing the code, the
  suggestion and an assessment, and waits for the user's decision on each; then applies the
  accepted fixes, verifies, commits, pushes, drafts a reply for each thread and posts only the
  text the user approved, and checks for comments newer than the last commit before merge. Use when the user wants to triage, go through or
  address PR review comments or findings.
---

# Review Triage

Not every review finding deserves a fix, and some are wrong. The user decides each one; this
skill makes each decision informed and makes sure none is missed. Replies are posted in the user's
name, so the user decides those too: what to do about a finding and what to say about it are two
separate decisions.

## Pipeline context

Read `.claude/pipeline.md` before you start. A name in double braces below, such as `{{base}}`,
stands for that name's value in its table.
If a value this skill uses is missing there, stop and tell the user which; do not
guess it.

## Inputs

- **PR number** — if not given, use the PR for the current branch:
  - **On GitHub**: `gh pr view --json number`
  - **On GitLab** (a merge request): `glab mr view {branch} -F json --jq .iid`

## Workflow

### 1. Fetch

The host's way (`{{hosting}}`).

**On GitHub:**

```bash
gh api repos/{owner}/{repo}/pulls/{n}/comments --paginate \
  --jq '.[] | {id, user: .user.login, path, line, created_at, in_reply_to_id, body}'
gh api repos/{owner}/{repo}/issues/{n}/comments --jq '.[] | {user: .user.login, body}'
```

Top-level comments (`in_reply_to_id == null`) are findings; replies are discussion.

**On GitLab**, comments live in discussions. `glab api` has no `--jq`, so pipe it to `jq`:

```bash
glab api projects/:id/merge_requests/{n}/discussions --paginate --output ndjson \
  | jq -c 'select(.notes[0].system | not) | {discussion: .id, resolved: .notes[0].resolved,
      path: .notes[0].position.new_path, line: .notes[0].position.new_line,
      notes: [.notes[] | {id, user: .author.username, created_at, body}]}'
```

A discussion whose first note has a `position` is a finding on the diff; its later notes are the
replies. A discussion with no `position` is a general comment, like a review summary.

Tell the user how many findings there are and their severities.

### 2. One finding per message

Order them so a finding another depends on comes first (e.g. a state change before the preview
that uses it); otherwise most severe first. For each:

- **Location** as a clickable `path:line`, and the relevant code
- **The claim**, in plain words
- **Your assessment** — verify the claim against the code before agreeing. Say *valid*,
  *partly valid* or *wrong*, and why. Check whether the suggested fix would break something
  the reviewer didn't see.
- **Proposed change** — the concrete code or test
- Ask: accept, reject, or change?

Wait for the decision. It settles what to do, not what to say: replies come in step 4. Apply an accepted change before presenting the next finding; for a new
test, confirm it fails when the behaviour it guards is broken.

### 3. Verify, commit, push

After the last finding, run the CI mirror (`{{pre-flight}}`, read as `.claude/pipeline.md` says), then:

```bash
git add {files changed for the accepted findings}
git commit -m "{type}({feature-name}): address review feedback on PR #{n}"
git push
```

If the plan lists several PRs and a branch that follows this one already exists on this machine, say that it now
lacks these fixes, and offer to merge this branch into it.

### 4. Reply, one approved text at a time

**Nothing is posted until the user has seen that exact text and approved it.** An approval covers one
reply. "Reply to them all" or "go ahead" before the drafts were shown approves none of them: show the
drafts.

Draft after the push, so a reply describes the code as it ended up:
- an accepted finding: what changed, and the commit hash
- a rejected finding: the reason the user gave, not a stronger or softer one

**Sound like the user.** Before the first draft, not earlier, open `~/.claude/ai-pipeline/reply-style.md`
with the `Read` tool. If it exists, it is their personal style note, with real replies of theirs and
corrections they made. Take the tone from it, never names, facts or details: its examples may come
from another project. Without it, write short,
plain and friendly, and say once, at the first draft, that they can give you a few of their own
replies to start one.

If `{{pipeline-files}}` is `private`, no draft and no commit message mentions the pipeline, SPEC.md,
PLAN.md or a criterion's number: the reviewer cannot see them.

Show one draft per message: the location, the comment it answers in one line, and the draft in a
code block, exactly as it would be posted. Ask: post it, edit it, or no reply?
- **Edited** — if the user gave the full new text, that is the approved text. If they described a
  change ("shorter", "don't thank them"), show the new draft and ask again.
- **No reply** — leave the thread alone.

Post an approved reply before you show the next draft. Post the approved text word for word: write it
to a file outside the repository (a new temporary folder) with the `Write` tool, and post the file. Text
inside a shell command can be changed by its quotes, backticks and `$`.
- **On GitHub**: `gh api -X POST repos/{owner}/{repo}/pulls/{n}/comments/{id}/replies -F body=@{file}`
- **On GitLab**: `glab api -X POST projects/:id/merge_requests/{n}/discussions/{discussion}/notes -F body=@{file}`

If the code a reply describes changes between its approval and its posting, the approval no longer
holds: show the reply again. If it changes after posting, draft a follow-up and ask in the same way.

At the end, say which threads got a reply and which did not. Leave resolving threads to the user.

**The style note.** When the user's edits show a habit (they always cut the thanks, they write in the
first person), offer once, after the last reply, to add it to the note, and show the lines you would
add. Write them only on a yes. The note is about the user, not the project: it stays on their
machine, never in the repository. Keep it to one page: about ten real replies and a short list of
habits, replacing the weakest example when it is full.

### 5. Is there a pattern?

Skip this if `{{lessons}}` is `none`. Look at the findings that were valid: which of them did the plan cause,
or could the plan have prevented? If two share a cause, or one was a real bug, offer to add a lesson to
`{{lessons}}`, which the architect and the plan verifier read for every feature. First read the file, so it
is not there already in other words. Show the exact line, in the file's own style: the pattern and the
failure it prevents, never who raised it. Add it only on a yes; if the file does not exist, create it
from `LESSONS_TEMPLATE.md` in the retrospective skill's folder (`<base directory>/../retrospective/`).

Commit it with nothing, and mention it nowhere, if `{{pipeline-files}}` is `private` or git does not track the
file. Otherwise commit it on this branch.

### 6. Before merge — late comments

A second review round can land after the fix commit, and it is easy to merge past. Before the
user merges:

**On GitHub:**

```bash
gh api repos/{owner}/{repo}/pulls/{n}/comments \
  --jq '.[] | select(.created_at > "{last commit time}") | {path, line, body}'
```

**On GitLab:**

```bash
glab api projects/:id/merge_requests/{n}/discussions --paginate --output ndjson \
  | jq -c '.notes[] | select((.system | not) and .created_at > "{last commit time}")
      | {path: .position.new_path, line: .position.new_line, body}'
```

Anything returned is unaddressed by definition — triage it the same way. Replies the user posted
through step 4 can show up here; skip those.
