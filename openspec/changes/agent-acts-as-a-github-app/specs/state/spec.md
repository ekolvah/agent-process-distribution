## ADDED Requirements

### Requirement: Board calls carry the person's board token
Every `gh` call of `set_status`, including those `start_change` and `finish_propose` make through
it and `start_change`'s read of the issue's Project Status, SHALL run with `GH_TOKEN` set to the
content of `~/.claude/agent-process-board-token` and without `GITHUB_TOKEN` and `GH_CONFIG_DIR`. When the file is missing or blank, the run SHALL exit 1
naming the file and the fix, the board-token step of Install's Prepare, before any write.

#### Scenario: Board token present
- **WHEN** `set_status`, `start_change` or `finish_propose` runs in a session holding the App's `GH_CONFIG_DIR`
- **THEN** each of its board calls carries the file's token as `GH_TOKEN` and no `GH_CONFIG_DIR`, and its issue and branch writes run as the App

#### Scenario: Board token missing
- **WHEN** `set_status`, `start_change` or `finish_propose` runs without the file
- **THEN** it exits 1 naming the file and the fix before it creates an issue or a branch or writes a field
