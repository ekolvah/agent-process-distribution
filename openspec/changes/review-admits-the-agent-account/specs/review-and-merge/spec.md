## ADDED Requirements

### Requirement: The review admits the agent account
The review job SHALL pass the Claude Code action `allowed_bots` set to the caller repository's
variable `AGENT_BOT`, and to no other value.

#### Scenario: Agent account's PR
- **WHEN** the review job's Claude Code step is read from `reusable-agent-review.yml`
- **THEN** its `allowed_bots` is `${{ vars.AGENT_BOT }}`, so an unset variable admits no bot, and no workflow passes `*`
