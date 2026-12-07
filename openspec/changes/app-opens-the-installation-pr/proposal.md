## Why

The upgrade to v3.35.0 opened all four consumer installation PRs as the person: trailer-search#27,
lampa-mediacenter#163, kinozal_scraper#658 and news-agent#42 read `author=ekolvah` (`gh pr view
--json author`, 2026-12-07). Each repository already carried the ruleset `agent-process person
approves` (`pull_request`, `required_approving_review_count: 1`, `bypass_actors: []`, read from
trailer-search), and GitHub does not count the author's approval (ADR 0050 D2). So the person's
approval could not merge the PR. Install step 3 says it does, and the PRs were merged only after
the App `ekolvah-agent-process` approved them at the person's request.

Root cause: `onboarding.Target.gh` and `gh_json` run `gh` with the session's inherited
environment (`init.py`, `env=None`). ADR 0050 D6 relies on that environment holding the App
token that the session-start hook minted. The hook mints only for the project the session
started in. A run from any other session, or after a failed mint, inherits the person's
keyring account. In that case `gh` falls back to the person with no warning (§IV). Here the
upgrade ran from a session of this repository over scratchpad clones.

Reproduction: a fake-runner test of a confirmed run with no `GH_CONFIG_DIR` in the
environment and the App's installation readable. Today its `gh pr create` and `gh issue create`
carry no App configuration directory.

## What Changes

- When the App's installation on the repository reads, `init` mints a token narrowed to the
  repository into a directory of its own run and opens the onboarding issue and the
  installation PR as the App, from any session. Otherwise it opens them as the person, never
  with the inherited identity.
- When the installation does not read and `agent-process person approves` exists, a planned
  `onboarding-pr` is `conflict` naming the App install, and the run exits 2 before any write.
- ADR 0050 D6 is amended accordingly.

## Capabilities

### New Capabilities

### Modified Capabilities
- `distribution`: adds *The App opens the installation PR*. *Init opens the installation PR*
  is unchanged.

## Impact

- Edited: `skills/agent-process/scripts/init.py` (onboarding identity, the single installation
  read, the lazy mint, the conflict input, the docstring), `skills/agent-process/scripts/onboarding.py`
  (`Target.unapprovable`, the `onboarding-pr` conflict), `skills/agent-process/scripts/manual.py` (the `Commands`
  adapter extracted from `installation`), `skills/agent-process/scripts/activate_protection.py`
  (`named` extracted from `plan`),
  `.agent-process/docs/adr/0050-the-agent-acts-as-a-github-app.md` (D6),
  `tests/publisher/init_harness.py` (`gh auth login` handler), `tests/publisher/test_init_remote.py`
  (the scenarios).
- Added: none. Removed: none. No new dependency; the mint reuses `app_token.login`.
