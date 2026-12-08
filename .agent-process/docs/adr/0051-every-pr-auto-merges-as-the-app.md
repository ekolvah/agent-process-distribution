---
status: "accepted"
date: 2026-12-08
decision-makers: ekolvah
---

# Every PR auto-merges as the App

## Context and Problem Statement

The approval ruleset needs a non-author approval, so the PRs the person approves are the App's
([ADR 0050](0050-the-agent-acts-as-a-github-app.md)) and Dependabot's. Auto-merge was enabled
per PR only by Delivery and Install, so any other PR waited for a manual merge after the
person's approval. How does the person's approval alone merge every PR, in every repository
with the process installed, after an upgrade too?

## Considered Options

* A managed `auto-merge.yml` that enables auto-merge with the App's token
* The same workflow with `GITHUB_TOKEN`
* A session hook that enables auto-merge after `gh pr create`

## Decision Outcome

Chosen: **a managed `auto-merge.yml` with the App's token.** A hook sees only Claude's Bash
calls; the workflow covers every way a PR is opened.

* **D2 — `pull_request_target` only, no checkout.** It runs the default branch's definition,
  so a head cannot edit the job that holds the key, and the job never runs head code. An
  approving `pull_request_review` would retry a missed run but runs the head's definition with
  the secret, so it is not used: a PR whose run did nothing is merged by hand or re-run.
* **D3 — the App's own token, minted in the job** by `actions/create-github-app-token`. A merge
  under `GITHUB_TOKEN` starts no workflow, so the merged PR's `task-readings` run would be lost
  (§III); an App token's merge starts it. The client id and key reach each repository through
  `init`'s post-merge transition `merge-app`, the key on standard input. Accepted trade-off:
  the key, valid for every repository the App is installed on, sits in each one.
* **D3a — the key is a secret of the environment `auto-merge`, deployable from the default
  branch only.** A repository secret reaches a workflow on any branch, so anyone who can push
  a branch, the App included (`workflows: write`), could read it. A `pull_request_target`
  run's ref is the default branch, so the job gets the key and a pushed branch's workflow does
  not. An environment that also deploys from another branch is a `merge-app` conflict. The
  client id is no secret: the repository variable `AGENT_APP_CLIENT_ID`.
* **D5 — a missing client id or key is a success with a warning** naming both (§IV): the agent
  cannot set the key, and `wait_for_pr` fails on any red check, so a red run would block every
  Delivery in a repository without the App or before `merge-app`.

### Consequences

* Good, because the person's approval merges every same-repository, non-draft PR once the
  required checks pass, and the merge starts the workflows that follow it.
* Bad, because a rotated or revoked key, or an uninstalled App, leaves a stale secret that
  `merge-app` reads by name as `unchanged`: the run then fails at minting and `wait_for_pr`
  exits 1 on a check the agent cannot fix. The fix is the person's:
  `gh secret delete AGENT_APP_KEY --env auto-merge`, then a rerun of `agent-process init`.

### Confirmation

`tests/publisher/test_auto_merge_workflow.py` checks the rendered workflow and the guard;
`tests/publisher/test_init_post_merge.py` checks `merge-app`. The first PR the workflow merges
is checked for its `task-readings` run.
