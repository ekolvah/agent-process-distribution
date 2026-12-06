## Context

ADR 0040 gives the agent its own identity through a second `gh` account, the bot. GitHub hid
that account: the users API answers 404 for it. Its collaborator permission still reads
`write`. `reusable-agent-review.yml` runs `anthropics/claude-code-action@v1` without
`allowed_bots`, and the action refuses the bot's PRs. Every caller, this repository's
`agent-review.yml` included, runs the reusable workflow from `@main`.

## Standard approach

- The action's own input. Its `action.yml` defines `allowed_bots`: "Comma-separated list of
  allowed bot usernames, or '*' to allow all bots. Empty string (default) allows no bots." In
  `src/github/validation/actor.ts`
  (https://github.com/anthropics/claude-code-action/blob/main/src/github/validation/actor.ts,
  read at `d305b0f` during this planning run), `checkHumanActor` catches the users API's "Not
  Found", treats the login as an App, and returns when `isAllowedBot(actor, allowedBots)` holds.
  Otherwise it throws the observed error. In `src/github/validation/permissions.ts`, which runs
  first, a login that does not end in `[bot]` is checked through
  `getCollaboratorPermissionLevel`. For `ekolvah-agent` that endpoint reads `write`.
- Repository variables for per-repository configuration: GitHub, "Store information in
  variables" (https://docs.github.com/en/actions/reference/workflows-and-actions/variables).
  Its section on reusable workflows: "For reusable workflows, the variables from the caller
  workflow's repository are used. Variables from the repository that contains the called
  workflow are not made available to the caller workflow."
- `github.actor`, GitHub, "Contexts reference"
  (https://docs.github.com/en/actions/reference/workflows-and-actions/contexts): "The username
  of the user that triggered the initial workflow run … Any workflow re-runs will use the
  privileges of `github.actor`". A rerun keeps the original actor; only a new push changes it.

## Goals / Non-Goals

**Goals:** a PR of the agent account passes `agent-review` again; no other bot is admitted.

**Non-Goals:** removing the dependence on a user account, which is the GitHub App migration of
#532; any change to the session identity, the board, or `init`'s account discovery.

## Decisions

- **D1 — a repository variable, not a literal or an input.** Each adopter has its own agent
  login, and the reusable workflow is shared. A literal could serve only one adopter. A caller
  input would change every caller's `agent-review.yml` and break
  `test_source_review_caller_passes_only_the_secret`. `${{ vars.AGENT_BOT }}` needs neither, and
  an unset variable reads as empty, which admits no bot. Alternative: `'*'` admits every bot
  that can open a PR, so it is rejected.
- **D2 — `agent-variable` in the post-merge run.** It comes right after `agent-project`, under
  the same agent-account condition, because the login is already in `run.login`. It reads the
  variable with `manual._names(run.t, "variable")` and writes it with `run.gh(["gh", "variable",
  "set", "AGENT_BOT", "--body", login, "--repo", repo])`, as `_auto_merge` writes, so the write
  runs with the person's token. `readings_setup.gh_step` is not used: it writes through
  `t.gh_write`, which the person's target does not swap. Five post-merge transitions become six.
- **D3 — bootstrap of this repository.** This repository's own `agent-review` runs the
  reusable workflow from `@main`, which has no `allowed_bots` until this PR merges. So the
  agent's delivery PR is refused like every other bot PR. The person sets `AGENT_BOT` here by
  hand (task 1.1), because no post-merge run reaches this repository before the merge. Every
  agent push to the PR head before the merge is refused with "non-human actor", as expected;
  after each one the person pushes one empty commit on top (tasks 5.1, 5.2). That `synchronize`
  run's actor is the person, so it passes; a rerun would not, because it keeps the agent as
  `github.actor`. The live approval ruleset reads `require_last_push_approval: false`, so the
  person still approves the bot-authored PR. No check is bypassed.

## Risks / Trade-offs

- GitHub may go further and revoke the hidden account's tokens or its collaborator access.
  Then this fix stops helping, and the App migration of #532 is the remedy. ADR 0040 records
  that.
- `allowed_bots` admits the named login only. A consumer whose agent login changes gets the new
  login from the next post-merge run.
- Rollback: revert the PR. An unset or stale `AGENT_BOT` admits nothing new.
