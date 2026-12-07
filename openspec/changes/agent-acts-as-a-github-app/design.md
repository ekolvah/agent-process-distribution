## Context

ADR 0040 gives the agent a machine user whose `gh` token the session-start hook exports as
`GH_TOKEN` (D1, D3); `init`'s post-merge steps invite it as a collaborator and a Project Writer.
The platform observations are under **Why** in `proposal.md`, from the spike on #532
(<https://github.com/ekolvah/agent-process-distribution/issues/532#issuecomment-7461124019>).

## Goals / Non-Goals

**Goals:** the agent's GitHub writes are an App installation's; the token outlives a one-hour
session; board writes keep working on private user-owned Projects; a new consumer's Install
names every person-only step.

**Non-Goals:** CI tokens (workflows keep `GITHUB_TOKEN` and the release token); the approval
ruleset of ADR 0040 D2, kept as is; organization-owned Projects; private consumer repositories
(the board token's scopes cannot read their issues; the `agent-board` row names it, D7); an App per
consumer.

## Standard approach

- JWT for an App: <https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app>
  — RS256, `iat` 60 s in the past, `exp` at most 10 minutes ahead, `iss` the App's client ID or
  App ID.
- Installation token: <https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation>,
  <https://docs.github.com/en/rest/apps/apps#create-an-installation-access-token-for-an-app>
  (`repositories` narrows the token; the response carries `expires_at` and `permissions`),
  <https://docs.github.com/en/rest/apps/apps#get-a-repository-installation-for-the-authenticated-app>
  (the installation's `id`, `app_slug` and `permissions`).
- Actions: <https://github.com/actions/create-github-app-token>. Local: `gh-token`,
  <https://github.com/Link-/gh-token>.
- `gh`: <https://cli.github.com/manual/gh_auth_login> (`--with-token`, `--insecure-storage`),
  <https://cli.github.com/manual/gh_help_environment> (`GH_CONFIG_DIR`).
- Hooks: <https://code.claude.com/docs/en/hooks> — `SessionStart` and `CLAUDE_ENV_FILE`,
  `PreToolUse` with a `Bash` matcher, `session_id` on every hook's stdin, exit 0 with
  `systemMessage` not blocking the call.
- Classic PAT scopes: <https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/scopes-for-oauth-apps>
  (`project`: read and write user and organization projects). Fine-grained PATs reach only
  organization Projects (#532). `gh project` itself also checks `read:org` and
  `read:discussion` before its calls, though the GraphQL mutations need only `project`
  (observed on #532).
- Workflow triggers: <https://docs.github.com/en/actions/writing-workflows/choosing-when-your-workflow-runs/triggering-a-workflow#triggering-a-workflow-from-a-workflow>
  — events of `GITHUB_TOKEN` start no workflow run; to start one, use "a GitHub App installation
  access token or a personal access token".

## Decisions

### D1 — ADR 0050 supersedes ADR 0040

ADR 0040's D1 and D3 are replaced and its rejected option "GitHub App" becomes the choice, so a
new ADR 0050 *The agent acts as a GitHub App* restates D2 and D4–D7 unchanged and ADR 0040's
status becomes `superseded by ADR-0050`. Editing ADR 0040 in place was rejected: its rejection
of the App is the record this decision reverses.

### D2 — Where the App's identity lives

- App ID: `git config agent-process.app-id` (global; a clone may override), as
  `agent-process.bot` was.
- Private key: `~/.claude/agent-process-app.pem`, beside ADR 0049's review token.
- Installation: read with the JWT from `GET /repos/{owner}/{repo}/installation` (the repository
  from `gh repo view`, as `set_status._repo` reads it). Its `app_slug` and `permissions` answer
  `init` without a mint: `manual agent-identity` names a 404 as "App not installed on <repo>",
  each write permission of D8 the installation lacks (`app_token.APP_PERMISSIONS`: contents,
  issues, pull_requests, workflows, actions), and an `administration: write` (it could edit D2's approval
  ruleset, as ADR 0040's `admin` check refused); `agent-variable` writes `app_slug`. This permissions read
  replaces ADR 0040's `viewerPermission` read as the proof of D1.
- The token is narrowed with `repositories: [<repo>]`.

### D3 — `app_token.py`, a new script

Problem: #532 — no local session can act as an App without a mint. Standards and why they do not
fit: `actions/create-github-app-token` runs only in Actions; `gh-token` and PyJWT are new
dependencies (§VII: asked, not added); `gh` has no App login. The script signs with
`openssl dgst -sha256 -sign` (observed on #532 with OpenSSL 3.2.1 of Git for Windows) and calls
the API with `urllib`, its errors mapped to `manual.Unreadable` as `readings_setup.Client._call`
does. Pure functions (JWT claims, base64url, expiry, reason text) carry unit tests; `openssl` and
HTTP sit behind an injected `typing.Protocol` (§II), as `manual.Grafana` does. It offers
`installation(project)` for `manual`, `login --dir <dir>` for session start and D9 (the
Bash tool's environment carries neither `session_id` nor `CLAUDE_PLUGIN_DATA`, so the caller
names the directory), and `pre-bash` for the
hook, run as `sh bin/agent-process app_token pre-bash` in `navigation_policy`'s non-blocking
form, and `end` for the `SessionEnd` hook.

### D4 — A session `GH_CONFIG_DIR`, refreshed before `Bash`

`CLAUDE_ENV_FILE` is read once, so a value exported there cannot change; a path can. Session
start writes `${CLAUDE_PLUGIN_DATA}/agent-gh/<session_id>/`: the App ID, repository and
installation id, the token logged in with `gh auth login --with-token --insecure-storage` (a
keyring entry would be shared across sessions), and `refresh-after` (expiry minus 35 minutes, so a call starts with more than `wait_for_pr`'s
30-minute default timeout left).
`app_token` runs that login with `identity_env()` plus the session `GH_CONFIG_DIR`: `gh` 2.87.3
refuses to store a token while `GH_TOKEN` is set (observed by the architect review), and D9's
caller still holds the released plugin's `GH_TOKEN`.
It exports `GH_CONFIG_DIR` and unsets the other identity variables (D6). Git keeps reaching the
token through `gh auth git-credential`, which reads `GH_CONFIG_DIR`.

The `PreToolUse` hook on `Bash`, behind the existing guard, runs `pre-bash` as the `Read` entry
runs `navigation_policy pre-read`, with no shell pre-check: Python takes `session_id` from stdin
and returns at once unless the session's directory exists and `refresh-after` has passed, so the
whole decision is under unit test. A refresh is one `openssl` sign and one POST, under a
lock file of that directory, re-checking `refresh-after` inside it, so parallel calls mint once
and never wait on the shared venv lock. It never blocks: a failure is exit 0 with
`agent-process agent token not refreshed` (§IV). A `SessionEnd` hook (`app_token end`) removes the session's own directory;
session start removes only directories whose stored `refresh-after` passed more than seven days
ago, the leftovers of sessions that never ended. A live session is never pruned by another.
`/clear` ends the session and starts one with a new `session_id` and `source` `clear`; Bash calls
after it see only the new start's exports (observed with Claude Code 2.1.330,
<https://github.com/ekolvah/agent-process-distribution/issues/532#issuecomment-7463596944>).
The `SessionStart` entry keeps no matcher, so it runs on `clear` and exports the new directory;
no later call names the one `end` removed.

Alternatives: a git credential helper alone (serves git, not `gh`); `GH_TOKEN` in the env file
(expires after an hour); a background refresher process (outlives or dies with the session
unobserved).

### D5 — Board calls with the person's `project` PAT

Decision (b) of #532. `manual.BOARD_TOKEN_FILE = "~/.claude/agent-process-board-token"` sits
beside `REVIEW_TOKEN_FILE` and is read by `manual._token_file`; `board_token()` returns the token
or the reason, for `set_status` and the `agent-board` row alike. Every call of `set_status` is a
board call (the repository's `projectsV2`, the issue URL, fields, item-add, item-edit), so its
entry points `set_status`, `area_options`, `check_area` and `status` (`start_change`'s `_status`,
moved here) take a `board` runner, default `board_gh` (`run_gh` with D6's
`identity_env(board_token())`). `start_change` and `finish_propose` take `board` beside their
`gh` and pass it on; `gh` (the App) keeps `gh issue create`, `gh issue develop` and the comment.
Tests inject both and assert which runner each call reached. `finish_propose` and `start_change`
call `board_token()` first and exit 1 on its reason, before any issue or branch write.

Observed before approval (<https://github.com/ekolvah/agent-process-distribution/issues/532#issuecomment-7462072792>): an installation token runs `gh issue develop`
(`createLinkedBranch`) and links the branch. A classic PAT writes the private user Project's
items through GraphQL with `project` alone, but `gh project item-add`, `field-list` and
`item-delete` fail with `unknown owner type`, and `item-edit` names the missing
`read:org read:discussion`, until the token holds them too.
With all three scopes and no `repo`, `gh issue view --json projectItems,url` (`status`,
`set_status._issue_url`) returns the issue's URL and its item with its Status
(<https://github.com/ekolvah/agent-process-distribution/issues/532#issuecomment-7462267392>).

The board token is a classic PAT with the scopes `project`, `read:org` and `read:discussion`
(the last two read-only), with an expiry. Rewriting `set_status` onto raw GraphQL would let it
drop to `project` alone; it is rejected as a larger diff than two read scopes (§VII); the person's own
`gh` login keeps `project`. Alternatives: the App alone (refused on user Projects, #532); the
person's keyring token (every `set_status` would then run with `repo` and `admin` rights the
agent no longer holds).

### D6 — One set of identity variables; `init` reads Projects as the person

`set_status` defines `IDENTITY_VARS = ("GH_TOKEN", "GITHUB_TOKEN", "GH_CONFIG_DIR")` and
`identity_env(token=None)`: the environment without them, plus `GH_TOKEN` when a token is given.
`person_env()` is `identity_env()`; `board_gh` runs with `identity_env(board token)`, replacing
`post_merge._Run.agent_env`; `plugin_env`'s export unsets the same names. Without
`GH_CONFIG_DIR` there, a "person" call in a session would run as the App.

The App token sees no private user Project (#532: `projectItems.totalCount` 0), so `init`'s
Project calls (`projectsV2` reads, `gh project copy`/`link`, `manual.areas`, `project_areas`) run
with `person_env()`; the `agent-board` read alone carries the board token (D7). `init`'s secret and variable reads and writes (`manual._names`, the `review-secret` and
task-readings steps) also run with `person_env()`: the App holds no Secrets or Variables
permission, and ADR 0040's bot did not need them either. The rest of `init` keeps the session's
identity: the installation and upgrade PRs stay the agent's, so the person can approve them.

### D7 — Post-merge steps and rows

`agent-collaborator` and `agent-project` go (an installed App needs no invitation; a Bot cannot
be a Project collaborator), with `_agent_login`, `--agent` and the `gh auth status` lookup.
`agent-variable` writes `app_slug` (`claude-code-action@v1` compares `allowed_bots` without
`[bot]`, case-insensitive; #532). The `agent-board` row reuses `post_merge.PROJECT_READ`
(`viewerCanUpdate`) and `set_status`'s `field-list` call with `board_gh`, so a token without
`read:org` or `read:discussion` fails the row as it would fail `set_status`;
`init_harness.FakeGitHub` answers both per token. On a private repository the board token cannot
read it, so the row names `cannot read`. Before a Project is linked (a first install's dry-run),
the row checks the file alone; the confirmed run after linking checks the Project too.

### D8 — Install's Prepare

The person, once: creates a GitHub App (no webhook; repository permissions Contents, Pull
requests, Issues, Workflows and Actions read-write (Actions for `gh run rerun` of
`resolve_review_thread`); Checks and Commit statuses read; Metadata
read), installs it on each consumer repository, saves its key to
`~/.claude/agent-process-app.pem`, runs `git config --global agent-process.app-id <id>`, and saves
a classic PAT with `project`, `read:org` and `read:discussion` to
`~/.claude/agent-process-board-token`. Per new consumer: install
the App on the repository. The machine-user steps go.

### D9 — Delivering this change

Until a release carries the new hook, this repository's sessions run the released plugin, whose
`GH_TOKEN` is the hidden machine user's, whose PRs get no workflow runs (PR #534). Deliver runs
each GitHub-writing command as
`env -u GH_TOKEN -u GITHUB_TOKEN GH_CONFIG_DIR="$(python skills/agent-process/scripts/app_token.py login --dir ~/.claude/agent-gh-delivery)" <command>`
from the worktree; `login` re-mints when `refresh-after` has passed, so a long review loop keeps a
valid token. Before that, with the person's confirmation, the person's identity sets this
repository's `AGENT_BOT` to the App's slug (`gh variable set`, a shared-state write), since
`agent-variable` writes it only after a release. The PR is then the App's, and its
`agent-review` run is the live acceptance of D2–D4 and of `allowed_bots` with the slug.

## Dropped guards and lost proofs

| Lost proof | New input's failure modes | Catcher reached |
|---|---|---|
| `agent-collaborator`: bot's `viewerPermission` WRITE, not ADMIN | App not installed; installed without a write permission of D8 (Actions included, for `gh run rerun`), or with Administration write | `manual agent-identity` from the installation read (every `init` run) and the session-start marker (every session) |
| `agent-project`: bot's `viewerCanUpdate` on the Project | PAT missing, expired, without `project`, `read:org` or `read:discussion`, of another user, or the repository private | `manual agent-board` (every `init` run); `board_token()` exit 1 in `finish_propose` and `start_change` before their writes; `gh` error from `set_status` |
| Token valid for the session | refresh fails mid-session (key removed, App uninstalled, network) | `PreToolUse` marker on the next due `Bash` call; then `gh` fails with 401 visibly |
| Bot's secret and variable reads and writes in `init` | App without Secrets or Variables permission | none needed: those calls run as the person (D6), asserted by `test_post_merge_steps_are_written` (reads), `test_init_review_secret.py::test_secret_set_from_token_file` and `test_init_readings.py::test_setup_performed` (writes) |
| Person calls see no agent token | `GH_CONFIG_DIR` left in a person call | `test_activate_protection.py::test_a_clone_with_the_agent_identity` on every PR head |

## Risks / Trade-offs

- [The key is long-lived and mints for every repository the App is installed on] → the token is
  narrowed to the project's repository; the key sits under `~/.claude` as the review token does.
  The agent can read it, as it could read the bot's keyring token before (ADR 0040 Consequences).
- [A single command running longer than 35 minutes outlives its token] → accepted; the longest
  the process runs, `wait_for_pr` at its 30-minute default, fits.
- [The App approves a PR another account authored] → unchanged from the bot in ADR 0040.
- [A session open more than seven days without ending loses its directory to another session's
  prune] → `gh` then reports no login on the next call; a restart of Claude Code runs session
  start again.

## Migration Plan

This repository first, then each consumer: the person does D8's Prepare; in this repository the
person's identity sets `AGENT_BOT` to the slug before the PR (D9), elsewhere `init` upgrade
writes `agent-variable` with it; the person removes `ekolvah-agent` from collaborators, runs
`gh auth logout --user ekolvah-agent` and `git config --global --unset agent-process.bot`.
Rollback boundary: reverting the PR restores the machine-user code, but the hidden account stays
unusable, so rollback is only useful before the person deletes the old identity.
