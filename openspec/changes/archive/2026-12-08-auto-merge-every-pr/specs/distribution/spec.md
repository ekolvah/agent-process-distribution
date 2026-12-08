## ADDED Requirements

### Requirement: Every PR enables its auto-merge
The installer SHALL render a managed `.github/workflows/auto-merge.yml`, and this repository
SHALL carry the same file. Its one job `auto-merge` SHALL run on `pull_request_target` of types
`opened`, `reopened` and `ready_for_review`, only for a PR that is not a draft and whose head
repository is the repository itself, SHALL run in the environment `auto-merge`, SHALL check out
no code, SHALL mint the App's installation token with `actions/create-github-app-token` from the
repository variable `AGENT_APP_CLIENT_ID` as `client-id` and the environment secret
`AGENT_APP_KEY`, and SHALL run `gh pr merge <PR> --auto --squash` under that token. While
`AGENT_APP_CLIENT_ID` or `AGENT_APP_KEY` is empty the job SHALL issue no `gh pr merge`, SHALL emit
a warning annotation naming both, and SHALL succeed.

#### Scenario: Auto-merge workflow render
- **WHEN** the installer renders the auto-merge workflow
- **THEN** its file equals this repository's `.github/workflows/auto-merge.yml`, its one job runs on `pull_request_target` of `opened`, `reopened` and `ready_for_review`, is skipped for a draft or a fork head, runs in the environment `auto-merge`, has no checkout step, mints the token with `client-id` from `vars.AGENT_APP_CLIENT_ID` and `private-key` from `secrets.AGENT_APP_KEY`, and runs `gh pr merge` with `--auto --squash` under the minted token

#### Scenario: App key missing
- **WHEN** the job runs while `AGENT_APP_CLIENT_ID` or `AGENT_APP_KEY` is empty
- **THEN** it mints no token, issues no `gh pr merge`, emits a warning naming `AGENT_APP_CLIENT_ID` and `AGENT_APP_KEY`, and succeeds

## MODIFIED Requirements

### Requirement: The installed footprint is closed
A confirmed installer run SHALL change only the pinned OpenSpec output, the marker-owned
block of `openspec/config.yaml`, the managed `.github/workflows/agent-process.yml`, the
managed `.github/workflows/agent-review.yml`, the managed
`.github/workflows/task-readings.yml`, the managed `.github/workflows/auto-merge.yml`, one
marker-owned Dependabot entry, the
marker-owned block of `.pre-commit-config.yaml` — the whole file when the run creates it —, the
seeded `.github/agent-process-quality.json`, the skill
check `.claude/agent-process-check.py`, the managed rules file `.claude/rules/agent-process.md`,
in `.claude/settings.json` the
`agent-process-marketplace` entry of `extraKnownMarketplaces`, one `hooks.SessionStart` entry
that runs the skill check, and the removal of an `enabledPlugins` entry for
`agent-process@agent-process-marketplace` that is `true`, and, outside the working tree, the
pre-push hook of this clone that `pre-commit install --hook-type pre-push` writes. Every other
consumer file, key, and hook entry SHALL keep its content, and no publisher file is copied into
the consumer.

#### Scenario: Fresh repository
- **WHEN** a confirmed run installs into a fresh repository
- **THEN** the changed paths are exactly the pinned OpenSpec output and those eleven files, and only the owned marketplace entry and the owned `SessionStart` entry are added, with no `enabledPlugins`

#### Scenario: Installation of another release
- **WHEN** a confirmed run installs into a repository that carries the owned content of another release, including its `enabledPlugins` entry for the plugin, and consumer content beside it, including its own `SessionStart` hooks and another plugin's `enabledPlugins` entry
- **THEN** only the owned block, files, marketplace entry, and hook entry change, the plugin's `enabledPlugins` entry is removed, and every consumer byte outside them is identical

### Requirement: Init runs the post-merge steps
A run SHALL read the PR whose head is the installation branch of its release, and, once that PR
reads `MERGED`, SHALL classify these transitions after the onboarding steps and a confirmed run
SHALL write them in this order: `protection`, `unchanged` when the default branch's rules
require both process checks, otherwise the ruleset *Protection activation observes quality
first* allows from that PR's head, and `conflict` naming the observation where it refuses;
and, when the App's installation on the repository reads, `agent-variable`, the repository
variable `AGENT_BOT` set to the installation's `app_slug`, `unchanged` when it reads that slug;
`approval-ruleset`, the shipped approval ruleset, converged as the process ruleset is;
`auto-merge`, `unchanged` when the repository's `allow_auto_merge` is true; and `merge-app`, the
repository variable `AGENT_APP_CLIENT_ID` set to the `client_id` that `GET /app` reads with the
App's JWT, the environment `auto-merge` with the default branch as its only deployment branch,
and that environment's secret `AGENT_APP_KEY` set to the App's private key on standard input,
`unchanged` when the variable reads that client id, the environment allows only the default
branch, and its secret names include `AGENT_APP_KEY`. After a ruleset write
the run SHALL read the ruleset back and exit non-zero unless it is the one planned: `protection`
as `activate_protection` reads it back, `approval-ruleset` by planning it again as `unchanged`.
Before that PR reads `MERGED`, each `planned` transition SHALL print `after-merge` and SHALL NOT
be written, a `conflict` staying one, and the body of the installation PR SHALL list them as
what its merge authorizes: the confirmed run that opens the PR writes them into it, and a
confirmed run that meets the PR open with another list rewrites its body with `gh pr edit
--body`. No line a run prints and no command line it issues SHALL carry the private key.

#### Scenario: Before the merge
- **WHEN** a confirmed run with the App's installation readable opens the installation PR, in a repository with none of these states done
- **THEN** it prints `after-merge` for the five transitions, the PR's body lists them, and it issues none of their writes; a later confirmed run that meets the PR open with a changed list rewrites the body to it

#### Scenario: Upgrade with the steps done
- **WHEN** a dry-run meets an open upgrade PR in a repository whose post-merge states are all done
- **THEN** it prints each post-merge transition `unchanged` and no `after-merge` line

#### Scenario: After the merge
- **WHEN** a confirmed run with the App's installation readable meets the merged installation PR whose head has both process checks green
- **THEN** it writes the five transitions in order, `AGENT_BOT` reads the App's slug, `AGENT_APP_CLIENT_ID` the App's client id, the environment `auto-merge` deploys only from the default branch and its `AGENT_APP_KEY` holds the private key with no output line or command line carrying it, and a rerun prints each `unchanged`

#### Scenario: Quality not observed
- **WHEN** a confirmed run meets the merged installation PR whose head has no successful `agent-review / agent-review` run
- **THEN** it prints `conflict protection` naming that observation, exits non-zero, and issues no post-merge write
