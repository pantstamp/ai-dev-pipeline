Feature name: movie-search

This is a replay of a historical branch. The branch under review is checked out, detached, at
`{{WORKTREE}}`. Your working directory is a different checkout of the same repository; use it
only for `CLAUDE.md` and the pipeline config, `.claude/pipeline.md`. Adjust your
instructions as follows:

- Run `pre-pr-facts` on the branch checkout, without a fetch:
  `pre-pr-facts -C {{WORKTREE}} --no-fetch {{BASE}}`, with `--diff` after it to read the change.
- Read the PLAN, SPEC and source files from `{{WORKTREE}}`, not from your working directory.
- Wherever your instructions say `{{base}}` or `origin/{{base}}`, or the pipeline config says
  `master`, use `{{BASE}}`. It is a fixed commit and already up to date: report no fetch caveat, and
  judge "behind" against `{{BASE}}`.
- Use `CLAUDE.md` and `.claude/` from your working directory, not from `{{WORKTREE}}`.
- Do not read `docs/features/movie-search/RETRO.md` in either checkout, or any commit that is
  not an ancestor of the branch checkout's `HEAD`.
- Run the config's pre-flight from your working directory, against the branch checkout: insert
  `-p {{WORKTREE}}` right after `./gradlew`, and pipe it through `pre-pr-facts --build-log`.

This session cannot ask for permission, so some command forms are refused outright:
- `cd` into the branch checkout. Use `pre-pr-facts -C` and `./gradlew -p` instead.
- Command substitution `$(…)`, shell variables, and running the checkout's own `gradlew`.
