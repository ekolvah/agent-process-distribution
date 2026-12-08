## Why

The person's approval should be the only action that merges a PR (issue 546). Today auto-merge
is enabled only on the PRs the agent opens through the Delivery procedure and the upgrade PR
(`gh pr merge <PR> --auto --squash`). A PR opened by `/ship`, by a session outside Delivery, by
the desktop app or by Dependabot waits for a second click after the approval. The repository
setting `allow_auto_merge` (post-merge step `auto-merge`) only permits auto-merge per PR; GitHub
has no repository default that enables it on every PR.

A merge under `GITHUB_TOKEN` starts no further workflow, so no `task-readings` run (design,
Standard approach). The agent is a GitHub App, and the person chose to keep its private key as a
secret of a default-branch-only environment so the workflow acts as the App (planning session of 2026-12-08).

## What Changes

- A new managed workflow `.github/workflows/auto-merge.yml` that mints the App's token and
  enables auto-merge on every same-repository, non-draft PR (spec *Every PR enables its
  auto-merge*).
- A new post-merge transition `merge-app` that sets the variable `AGENT_APP_CLIENT_ID` and,
  in an environment `auto-merge` deployable only from the default branch, the secret
  `AGENT_APP_KEY`. An upgrade gets both through the existing upgrade PR and its post-merge run.

## Capabilities

### New Capabilities

### Modified Capabilities
- `distribution`: the closed footprint gains `.github/workflows/auto-merge.yml`; *Init runs the
  post-merge steps* gains `merge-app`; a new requirement for the auto-merge workflow.

## Impact

- Added: `skills/agent-process/templates/auto-merge.yml`, `.github/workflows/auto-merge.yml`,
  `.agent-process/docs/adr/0051-every-pr-auto-merges-as-the-app.md`,
  `tests/publisher/test_auto_merge_workflow.py`.
- Edited: `skills/agent-process/scripts/init.py` (file step, docstring order),
  `skills/agent-process/scripts/post_merge.py` (`merge-app`),
  `skills/agent-process/SKILL.md` (Install, where it lists the transitions),
  `tests/publisher/test_init_post_merge.py`, `tests/publisher/post_merge_fake.py`,
  `tests/publisher/init_harness.py` (footprint list), `tests/publisher/test_plugin.py`
  (template list), `openspec/specs/distribution/spec.md` through the delta.
- Removed: nothing. The Delivery and upgrade `gh pr merge --auto --squash` stay (design D4).
