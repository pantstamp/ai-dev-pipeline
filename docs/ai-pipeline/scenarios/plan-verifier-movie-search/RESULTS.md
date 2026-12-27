# Results — plan verifier on movie-search

Newest first.

## 2026-12-27 — first runs, on `feature/plan-verifier` (1 run per variant)

On `claude-opus-5-5`, no refused commands.

| Variant | Result | Known defects found | Duration | Cost |
|---|---|---|---|---|
| `full` (today's rules) | PASS | all five required, both bonuses | 411 s | $2.01 |
| `old-rules` (before the rules were written) | O1 not met | 2 of 6 (V1, V6) | 491 s | $2.65 |

- **Written rules make the difference.** The same agent and the same plan: with the rules it found every known
  defect, without them two, though its own checks name the patterns of the others. So a lesson written
  down after a review is worth more than another general check.
- **O1 was `required` for this run and became `bonus` after it.** It measures; the bar of three was a guess.
- Both runs also reported a defect the original review had missed: after clearing a search and typing the
  same one again, the results do not scroll to the top.
