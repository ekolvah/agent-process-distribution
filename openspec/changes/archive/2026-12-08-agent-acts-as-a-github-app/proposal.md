## Why

On 2026-12-06 GitHub hid the agent's machine user `ekolvah-agent` (`GET /users/ekolvah-agent`
→ 404, issue #532): `agent-review` refuses every bot PR as a "non-human actor (actor not found
on GitHub)", and a PR the hidden account opens gets no workflow runs at all (PR #534, no
`github-actions` check suite on any head). A machine user is subject to GitHub's anti-spam
heuristics; a GitHub App is not. ADR 0040 accepted that risk when it chose a bot account.

The spike recorded on #532 settles the platform facts this change builds on:

- An installation token cannot add an item to a user-owned Project v2 or set its Status
  (`addProjectV2ItemById` → `FORBIDDEN: Resource not accessible by integration`), it does not
  see the issue's Project items (`projectItems.totalCount` = 0), and a `Bot` cannot be a
  Project collaborator (`ProjectV2Actor` = `Team`, `User`). Every consumer Project except the
  public template is private and user-owned (`ekolvah` #1, #11, #14, #15: `public: false`; all
  linked repositories `PUBLIC`, read 2026-12-06).
- A JWT signed with `openssl dgst -sha256 -sign` mints a `ghs_` installation token
  (`POST /app/installations/{id}/access_tokens` → 201, `expires_at` one hour ahead); no Python
  dependency is needed.
- `CLAUDE_ENV_FILE` is read once per session, so a `GH_TOKEN` exported there expires after an
  hour. `gh auth login --with-token` accepts the `ghs_` token in a separate `GH_CONFIG_DIR`, and
  `gh auth git-credential` serves git from the same store.
- `<slug>[bot]` resolves as `type: Bot`; `claude-code-action@v1` lower-cases and strips
  `[bot]` on both sides of `allowed_bots`, so `vars.AGENT_BOT` holds the App's slug.

The person chose option (b) on #532: board writes use the person's classic PAT; everything else
runs as the App. `gh project` refuses a PAT without `read:org` and `read:discussion` even where
the API needs only `project` (observed on #532), so the PAT carries those three scopes.

## What Changes

- **BREAKING** The agent acts as an installation of the person's GitHub App, not as a machine
  user. The session-start hook mints an installation token for the project's repository from
  the App ID in `git config agent-process.app-id` and the key `~/.claude/agent-process-app.pem`,
  stores it in a per-session `GH_CONFIG_DIR`, and exports that directory instead of `GH_TOKEN`.
- A `PreToolUse` hook on `Bash` re-mints the token when less than 35 minutes of it remain.
- `set_status` and `start_change`'s Status read run with the person's classic PAT (`project`,
  `read:org`, `read:discussion`) from `~/.claude/agent-process-board-token`; without it they exit 1 before any write.
- `init`'s Project reads and writes run as the person, as its admin steps already do.
- `init`'s post-merge steps drop `agent-collaborator` and `agent-project`; `agent-variable`
  sets `AGENT_BOT` to the App's slug. `manual agent-identity` names the installation read's reasons (the App
  not installed on the repository among them); a new `manual agent-board` row names a missing
  board token or one that cannot update the linked Project. **BREAKING** `--agent` and the
  `gh auth status` account lookup go.
- Install's Prepare creates and installs the App, saves its key and the board token, and sets
  `agent-process.app-id`; the machine-user steps go.
- A new ADR 0050 supersedes ADR 0040 and carries its D2 and D4–D7 unchanged.

Depends on PR #535 (#534 reopened by the person; `allowed_bots: ${{ vars.AGENT_BOT }}` and the `agent-variable` step): its
spec text is this change's base; Group 0 starts after it merges.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `distribution`: the session-start identity, its refresh, `init`'s identity and board-token
  rows, the post-merge steps, Install after the merge, and the agent account lookup (removed).
- `state`: the board token for Project writes and Status reads.

## Impact

Edited:

- `skills/agent-process/scripts/plugin_env.py` — `GH_CONFIG_DIR` export from `app_token`'s
  login, pruning of session directories a week past `refresh-after`.
- `skills/agent-process/scripts/manual.py` — `agent_token` replaced by the installation read;
  `agent-identity` and `agent-board` rows; `BOARD_TOKEN_FILE`, `board_token()`; `BOT_KEY` removed; `_names` runs as the person.
- `skills/agent-process/scripts/post_merge.py` — `agent-collaborator`, `agent-project` and
  `_agent_login` removed; `agent-variable` takes the App's slug.
- `skills/agent-process/scripts/init.py` — `--agent` removed; Project calls run as the person.
- `skills/agent-process/scripts/set_status.py` — `IDENTITY_VARS`, `identity_env`, the board
  runner, the Status read moved from `start_change`.
- `skills/agent-process/scripts/start_change.py`, `finish_propose.py` — `board_token()` checked
  before their writes.
- `skills/agent-process/scripts/project_areas.py` — runs as the person (called from `init`).
- `skills/agent-process/scripts/readings_setup.py` — the `review-secret` and task-readings
  writes run as the person.
- `hooks/hooks.json` — `PreToolUse` `Bash` and `SessionEnd` entries.
- `skills/agent-process/SKILL.md` — Prepare, steps 2, 4 and 5, the plugin paragraph.
- `README.md` — "bot account" → the agent's GitHub App.
- `.agent-process/docs/adr/0040-the-agent-runs-under-its-own-identity.md` — status
  `superseded by ADR-0050`.
- `openspec/specs/distribution/spec.md`, `openspec/specs/state/spec.md` — at archive.
- Tests: `tests/publisher/test_session_start.py`, `test_init_post_merge.py`,
  `test_init_remote.py`, `init_harness.py`, `init_reads.py`, `test_set_status.py`,
  `test_start_change.py`, `test_activate_protection.py`, `test_planning_workflow.py`,
  `test_plugin.py`, `test_init_review_secret.py`, `test_init_readings.py`.

Added:

- `skills/agent-process/scripts/app_token.py` — JWT via `openssl`, installation read, token
  mint, `login` into the session `GH_CONFIG_DIR`, `pre-bash` refresh.
- `tests/publisher/test_app_token.py`.
- `.agent-process/docs/adr/0050-the-agent-acts-as-a-github-app.md`.

Removed: none (the machine-user code paths are edits of the files above).

Dependencies: no Python package; the `openssl` binary already on PATH with Git for Windows,
macOS and Linux.
