---
status: "accepted"
date: 2026-12-06
decision-makers: ekolvah
---

# The agent acts as a GitHub App

## Context and Problem Statement

[ADR 0040](0040-the-agent-runs-under-its-own-identity.md) gave the agent a machine account whose
`gh` token the session-start hook exported as `GH_TOKEN`. GitHub hid that account: its users
API answers 404, its PRs are invisible to others and start no workflow run, so the agent could
no longer deliver. GitHub's heuristics do not hide a GitHub App, and an App's installation token
is a documented way to start workflow runs. An installation token expires within an hour, and an
App cannot be a collaborator of a private user-owned Project.

## Considered Options

* A GitHub App, its token minted locally per session, and the person's classic PAT for the board
* A new machine account
* The App's token in `GH_TOKEN` of the session-env file

## Decision Outcome

Chosen: **a GitHub App**. ADR 0040's D1 and D3 are replaced; its D2 and D4–D7 carry over
unchanged in substance, the App in place of the bot.

* **D1 — the App.** The person creates an App (no webhook; Contents, Pull requests, Issues,
  Workflows and Actions read-write; Checks and Commit statuses read; Metadata read), installs it
  on each consumer repository, saves its key to `~/.claude/agent-process-app.pem` and runs
  `git config --global agent-process.app-id <id>` (a clone may override). `app_token.py` signs
  an RS256 JWT with the `openssl` binary, so no dependency is added, and reads
  `GET /repos/{repo}/installation`. That read is the identity's proof: `init`'s
  `manual agent-identity` row names an unset App ID, a missing key, a refused JWT, an App not
  installed, each write permission of `APP_PERMISSIONS` the installation lacks, and an
  `administration: write` (it could edit D2's ruleset). `init`'s `agent-variable` step writes the
  installation's `app_slug` to `AGENT_BOT`; no collaborator or Project invitation is needed.
* **D2 — the gate.** The ruleset `agent-process person approves` on the default branch requires
  one approving review and dismisses stale reviews on push; its bypass list is empty. GitHub
  does not count the author's approval, so the App cannot approve its own PR, and an App push
  after the approval dismisses it. Layered on `agent-process default branch` (0 approvals), the
  most restrictive rule wins. `require_last_push_approval` stays off. Updating dismisses an
  approval, so the person updates first and approves last. Auto-merge may carry out the
  person's approval.
* **D3 — the token per session.** In a project whose `openspec/config.yaml` holds the
  agent-process block, session start runs `app_token login --dir
  ${CLAUDE_PLUGIN_DATA}/agent-gh/<session_id>`: it mints a token narrowed to the repository,
  stores it there with `gh auth login --with-token --insecure-storage` (a keyring entry would be
  shared across sessions) and records `refresh-after`, the expiry minus 35 minutes, more than
  `wait_for_pr`'s 30-minute default. The env file exports that `GH_CONFIG_DIR` and unsets
  `GH_TOKEN` and `GITHUB_TOKEN`; git reaches the token through `gh auth git-credential`. The
  env file is read once, so the path stays and its content is refreshed: a `PreToolUse` hook on
  `Bash` runs `app_token pre-bash`, which returns at once unless `refresh-after` has passed and
  re-mints under the directory's lock file, so parallel calls mint once. A failed refresh never
  blocks the call; it prints `agent-process agent token not refreshed`. A `SessionEnd` hook
  removes the session's directory; session start prunes directories whose `refresh-after`
  passed more than seven days ago. The token passes through no chat and no output.
* **D4 — the release PR.** The release workflow approves the PR with `GITHUB_TOKEN` before it
  enables auto-merge ([ADR 0031](0031-release-prs-merge-without-the-person.md) D4). The PR's
  author is the person's release token, so the approval of `github-actions` counts.
* **D5 — no command guard.** The approval refuses `gh pr merge` in every form; the
  default-branch ruleset refuses a push to `main` and a force push to it; the App has no
  administration permission; `quality` runs on the head a `--no-verify` push skipped. Each
  session start where no token is minted prints `agent-process agent identity not set` with
  the reason.
* **D6 — the person's steps run as the person.** `set_status` defines `IDENTITY_VARS`
  (`GH_TOKEN`, `GITHUB_TOKEN`, `GH_CONFIG_DIR`) and `person_env()`, the environment without
  them, so a call falls back to `gh`'s stored active account. `activate_protection`, `init`'s
  post-merge steps, its Project calls (the App sees no private user Project), and its secret and
  variable reads and writes (the App holds no such permission) run that way, behind `--dry-run`
  and the person's yes to `--confirm`. `init` opens the installation and upgrade PRs, and their
  issue, as the App when its installation reads, with a token minted into a temporary
  `GH_CONFIG_DIR`, otherwise as the person, so the person can approve them; when the approval
  ruleset exists, or cannot be read, without the App, the PR is a `conflict` naming Install's
  Prepare, since the person cannot approve their own PR.
* **D7 — the approval merges.** Right after `gh pr create` the agent runs
  `gh pr merge <PR> --auto --squash`; the approval ruleset holds the PR, so the person's
  approval merges it. `init` enables auto-merge only after the approval ruleset, and Install runs
  `gh pr merge --auto` on the installation PR only when both read `unchanged`. `wait_for_pr`
  exits 4 on a PR no longer open.
* **D8 — the board token.** The App is refused on a private user-owned Project, and a
  fine-grained PAT reaches only organization Projects. The person saves a classic PAT with
  `project`, `read:org` and `read:discussion` (the last two read-only, which `gh project`
  checks before its calls) to `~/.claude/agent-process-board-token`. Every `set_status` call
  runs with `identity_env(<board token>)`; `start_change` and `finish_propose` read the file
  first and exit 1 without it, before any issue or branch write, while `gh issue create`,
  `gh issue develop` and the comment stay the App's. `init`'s `manual agent-board` row reads the
  Project's `viewerCanUpdate` and its `field-list` with that token; before a Project is linked it
  checks the file alone.

### Consequences

* Good, because the agent's PRs are visible and run workflows, and a merge is refused
  server-side until the person approves.
* Good, because the session's token expires within an hour and covers one repository.
* Bad, because the App's key is long-lived, mints for every repository the App is installed on,
  and is readable by the agent, as the bot's keyring token was.
* Bad, because a single command running longer than 35 minutes outlives its token, and a
  session open more than seven days without ending loses its directory to another session's
  prune.
* Bad, because the gate does not hold against an agent that deliberately goes around its env
  (`env -u GH_CONFIG_DIR` falls back to the person's keyring token), as under ADR 0040.
* Bad, because the board token is a second credential with the person's Project rights.

### Deletion condition

Remove the App's key, `app_token` and the session directories when local Claude Code gets a
session-scoped GitHub credential, as cloud sessions do; the ruleset stays.

### Confirmation

`tests/publisher/test_app_token.py` holds D1's reasons and D3's mint, refresh, lock and end;
`tests/publisher/test_init_post_merge.py::test_agent_identity_pending_is_manual`,
`::test_agent_identity_holds` and `::test_post_merge_steps_are_written` D1 and D6;
`tests/publisher/test_activate_protection.py::test_approval_ruleset_body` D2;
`tests/publisher/test_session_start.py::test_session_start_takes_the_agent_token`,
`::test_session_start_reports_a_missing_identity`, `::test_session_start_reports_the_marker` and
`::test_session_start_prunes_only_week_old_session_dirs` D3 and D5;
`tests/publisher/test_plugin.py::test_plugin_hooks_refresh_the_token_in_an_adopted_repository`
D3's hooks;
`tests/publisher/test_reusable_workflows.py::test_release_workflow_approves_and_enables_auto_merge`
D4; `tests/publisher/test_activate_protection.py::test_a_clone_with_the_agent_identity`,
`tests/publisher/test_init_review_secret.py::test_secret_set_from_token_file` and
`tests/publisher/test_init_readings.py::test_setup_performed`,
`tests/publisher/test_init_remote.py::test_app_opens_the_pr_from_another_session`,
`::test_first_install_opens_the_pr_as_the_person` and
`::test_approval_ruleset_without_the_app_is_a_conflict` D6;
`tests/publisher/test_pr_delivery.py::test_pr_no_longer_open` and
`tests/publisher/test_planning_workflow.py::test_upgrade_approval_is_its_consent` D7;
`tests/publisher/test_set_status.py::test_board_calls_carry_the_board_token`,
`::test_missing_board_token_writes_nothing`,
`tests/publisher/test_start_change.py::test_missing_board_token_creates_no_issue_or_branch` and
`tests/publisher/test_init_post_merge.py::test_agent_board_pending_is_manual` D8. Live: a PR
opened with the App's token is authored by `<slug>[bot]`, runs its workflows and passes
`agent-review` with `AGENT_BOT` set to the slug.

## Pros and Cons of the Options

* A new machine account — GitHub's heuristics may hide it again, and nothing observable warns
  before they do.
* `GH_TOKEN` in the session-env file — the file is read once, so the token expires after an
  hour of a longer session.
