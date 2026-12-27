---
name: cost-report
description: >
  Shows what the work on a feature or branch cost: estimated dollars, active time and tokens, per
  pipeline stage, from Claude Code's local logs. Use when the user asks what a feature, ticket, branch
  or PR cost, how many tokens or how much time it took, which stage was the most expensive, or to
  compare the cost of features.
---

# Cost Report

Shows the numbers and what stands out. It changes nothing.

## Workflow

### 1. Run the report

The script ships with this plugin. Run it on its own, with no `cd`, pipe or chaining, so a project can
allow it once (`Bash(pipeline-cost *)`):

- `pipeline-cost {feature-name}` — a feature: its branch and its retrospective's branch
- `pipeline-cost {branch}` — one exact branch, such as `feature/user-profiles`
- `pipeline-cost` — the current branch
- `pipeline-cost --all` — every branch, most expensive first; use it to compare, or when a name is
  not found

For a PR or a ticket, find its branch first.

It reads only Claude Code's logs of this project and prints counts, never what was said. If it
fails, say why. Do not read the log files yourself instead: they hold whole conversations.

### 2. Show it

Show the table as it was printed, then at most three short observations the numbers support, such as
the most expensive stage, or many cached tokens from one long session. Do not guess at causes the
numbers do not show.

Keep the script's notes with the table, in plain words: the dollars are an estimate at API list
prices and not a subscription's bill, they read a little low, and only this machine's work is
counted. If it says a model has no price, say the total is missing that part.

### 3. When the company pays other prices

The report uses public prices unless the project has `.claude/pipeline-prices.json`. The logs do not
say what a company pays, so never guess it. When the user knows their price, offer to write the file
from what they tell you; every key is optional:

```json
{ "name": "company contract", "multiplier": 0.85 }
```

`multiplier` applies to the public prices: 0.85 is 15% off. For a different price list, use `models`
with `input`, `write_5m`, `write_1h`, `read` and `output` for each model, in dollars per million
tokens. If they do not know their price, say who does: whoever manages the company's Claude account
or cloud bill.

**Such prices are often confidential.** Before writing the file, ask whether it may be committed. If
not, or if the repository is public, add it to `.gitignore` first.

### 4. When the prices may be old

If the report says so, or the user asks whether the prices are right, offer to run
`pipeline-cost --check-prices`. It downloads the public pricing page, compares every price and changes
nothing.
- **All match** — say so; the report stands.
- **Some differ, or a model is new** — show the lines, and say which of the report's models they
  touch. The fix is a new plugin version with an updated `prices.json`; do not edit the installed
  plugin's copy, which the next update replaces.
- **The page could not be read** — say that nothing was compared, not that the prices are right.
