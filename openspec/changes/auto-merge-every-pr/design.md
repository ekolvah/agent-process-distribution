## Context

The agent is a GitHub App (ADR 0050): sessions mint hour-long installation tokens from the
private key at `~/.claude/agent-process-app.pem` and the App id in `git config
agent-process.app-id`. The approval ruleset needs a non-author approval, so the PRs the person
approves are the App's and Dependabot's. Auto-merge is enabled per PR, today only in Delivery
and Install.

## Standard approach

- GitHub's pattern for enabling auto-merge from a workflow: `gh pr merge --auto` in a job with
  `contents: write`, `pull-requests: write`
  (https://docs.github.com/en/code-security/dependabot/working-with-dependabot/automating-dependabot-with-github-actions).
- GitHub's pattern for acting as an App in a workflow: `actions/create-github-app-token@v3`
  with the App's identifier in a variable and its private key in a secret
  (https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/making-authenticated-api-requests-with-a-github-app-in-a-github-actions-workflow),
  with `client-id` (v3 deprecates `app-id`); the installer reads the client id with `GET /app`
  under the JWT it already signs.
- `GITHUB_TOKEN` events start no workflow, `closed` included; an App installation token's do
  (https://docs.github.com/en/actions/concepts/security/github_token).
- An environment's secrets reach only jobs that name it, and its deployment branches limit
  which refs may
  (https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments).
- `pull_request_target` "runs in the context of the default branch of the base repository"
  (https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request_target).

## Goals / Non-Goals

**Goals:** every same-repository, non-draft PR into the default branch merges on the person's
approval and green required checks, in every repository where the App is installed, after an
upgrade too.

**Non-Goals:** the person's own PRs (the ruleset refuses self-approval); fork PRs.

## Decisions

**D1 — A managed workflow, not a session hook.** It covers every way a PR is opened, where a
hook sees only Claude's Bash calls. Inline: no logic to version, so no reusable callee.

**D2 — `pull_request_target` only, no checkout.** It runs the default branch's definition, so a
head cannot edit the job that holds the key, and the job never runs head code. An approving
`pull_request_review` would retry missed runs but runs the head's definition with the secret,
so it is not used: a PR whose run did nothing is merged by hand or its run re-run.

**D3 — The App's own token, minted in the job (the person's choice, 2026-12-08).** A
`GITHUB_TOKEN` merge would start no `task-readings` run (§III); an App token's merge does, per
the page cited above (Risks: observed live). The client id and key reach the repository
through a post-merge transition `merge-app`, since post-merge already reads the installation
and the merge of the installation PR is the consent to its writes; key on standard input
through `readings_setup.gh_step`. Trade-off accepted by the person: the key, valid for every
repository the App is installed on, sits in each one.

**D3a — An environment secret, deployable from the default branch only.** A repository secret
reaches a workflow on any branch of the repository, so anyone who can push a branch, the App
included (`workflows: write`), could read the key. The environment `auto-merge` admits only the
default branch, and a `pull_request_target` run's ref is the default branch, so the job gets the
key and a pushed branch's workflow does not. The client id is no secret: a repository
variable.

**D4 — Keep the Delivery and Install `gh pr merge --auto --squash`.** The workflow's call on an
already enabled PR is a no-op; removal waits until the workflow is observed.

**D5 — Missing id or key: success with a warning.** `wait_for_pr` fails on any red check, and
the agent cannot set the key, so a red run would block every Delivery in a repository without
the App or before `merge-app`. The degraded run carries a warning annotation naming both
(§IV). The installation PR gets no run: the default branch has no workflow yet.

## Risks / Trade-offs

- [Dependabot PRs may get no Actions secrets under `pull_request_target`; GitHub documents only
  that `pull_request` runs get none] → the run then warns (D5) and the PR is merged by hand;
  the first Dependabot PR after delivery is checked, and a finding becomes an issue.
- [A rotated key leaves a stale secret, since `unchanged` reads names only; a revoked key or an
  uninstalled App likewise] → the run fails at minting and `wait_for_pr` exits 1 on a check the
  agent cannot fix; the agent then reports it to the person with the ADR's fix (`gh secret
  delete AGENT_APP_KEY --env auto-merge` and a rerun of `init`) instead of fixing rounds.
- [The App token's merge starting `task-readings` is documented, not yet observed here] → the
  first PR this workflow merges is checked for its `task-readings` run; a missing run becomes
  an issue.

## Migration Plan

Consumers get the file through the next upgrade PR and the id and key through its post-merge
run. This repository has no merged installation PR, so `init` would print `after-merge
merge-app` and write nothing; the PR report names the person's one-time commands instead:
`gh variable set AGENT_APP_CLIENT_ID --body <client id>`, `gh api -X PUT
repos/<repo>/environments/auto-merge` with a custom deployment branch policy, `gh api -X POST
repos/<repo>/environments/auto-merge/deployment-branch-policies -f name=main`, and `gh secret
set AGENT_APP_KEY --env auto-merge < ~/.claude/agent-process-app.pem`. Rollback: delete the
workflow file and the environment.
