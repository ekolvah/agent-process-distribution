## Why

On 2026-12-06 GitHub hid the agent's machine account `ekolvah-agent`. `gh api users/ekolvah-agent`
answers `HTTP/2.0 404 Not Found`. Its pushes and API writes still work, and
`gh api repos/ekolvah/agent-process-distribution/collaborators/ekolvah-agent/permission` still
reads `write`. Every bot PR fails `agent-review` all the same:
`anthropics/claude-code-action@v1` rejects the actor with `Workflow initiated by non-human actor:
ekolvah-agent (actor not found on GitHub)`.

Root cause: the action's actor check treats a login the users API cannot resolve as a GitHub
App, and admits it only when its `allowed_bots` input lists it. `reusable-agent-review.yml`
passes no `allowed_bots`, which means no bots at all. Moving the agent to a GitHub App (#532)
removes the dependence on a user account. That is the larger change, and it stays in #532.
This change restores bot PRs now.

## What Changes

- `reusable-agent-review.yml` passes `allowed_bots: ${{ vars.AGENT_BOT }}` to the Claude Code
  action. An unset variable admits no bot, which is the behaviour before this change. `*` is
  never passed.
- A new post-merge transition of `init`, `agent-variable`, comes after `agent-project`. It sets
  the repository variable `AGENT_BOT` to the agent account's login and reads `unchanged` when the
  variable already holds it.
- ADR 0040 records the consequence: a hidden agent account needs `AGENT_BOT`, and the GitHub App
  of #532 remains the fix for the account itself.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `distribution`: the post-merge steps gain `agent-variable`.
- `review-and-merge`: the review job admits the agent account named by `AGENT_BOT`.

## Impact

- Edited:
  - `.github/workflows/reusable-agent-review.yml`
  - `skills/agent-process/scripts/post_merge.py`
  - `skills/agent-process/SKILL.md` (the post-merge list of Install)
  - `.agent-process/docs/adr/0040-the-agent-runs-under-its-own-identity.md` (Consequences)
  - tests: `tests/publisher/test_init_post_merge.py`, `tests/publisher/test_reusable_workflows.py`, `tests/publisher/init_reads.py`
- Added: nothing. Removed: nothing.
- Platform: the person sets `AGENT_BOT` in this repository once, by hand (task 1.1). Consumers get
  it from their next post-merge run.
