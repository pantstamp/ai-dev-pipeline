# LESSONS.md template

Create the file at `{{lessons}}` with this content the first time there is a lesson to add. It holds
**only lessons that help write or check a plan**: the architect and the plan verifier read it for
every feature, so every line costs attention.

```markdown
# Plan lessons

Short lessons from retrospectives. The architect and the plan verifier read them for every feature.
A cleanup is due past 30. A lesson leaves when it becomes a project rule or an automated check.

Retrospectives since the last cleanup: 0

| # | Lesson | Added | From | Helped |
|---|---|---|---|---|
| L1 | {what to do or check, and the failure it prevents, in one or two sentences} | {date} | {PR} | 0 |
```

`Helped` counts the features where a lesson led the plan verifier to a finding that was accepted. The
architect raises it. A number is never reused.
