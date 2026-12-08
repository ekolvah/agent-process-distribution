## MODIFIED Requirements

### Requirement: A Claude session start takes the agent's token
In a project directory that carries `.github/workflows/agent-process.yml`, the plugin's
session-start hook SHALL, when the conditions of `manual agent-identity` hold, mint an
installation token for the project's repository, log it in as the only `github.com` account of
a `gh` configuration directory of the session, and append to `CLAUDE_ENV_FILE` the export of
that directory as `GH_CONFIG_DIR` and the removal of `GH_TOKEN` and `GITHUB_TOKEN`. Otherwise it
SHALL export nothing, exit 0, and add to its `systemMessage` and `additionalContext`
`agent-process agent identity not set`, the reason, and the fix: the App steps of Install's
Prepare in the agent-process skill, then the restart of Claude Code. In a project directory
without that workflow it SHALL do neither, whatever `openspec/config.yaml` holds.

#### Scenario: Token taken
- **WHEN** a session starts in a project that carries the workflow, and the conditions of `manual agent-identity` holding
- **THEN** the env file exports `GH_CONFIG_DIR` as a directory whose `gh` account holds the minted token and unsets `GH_TOKEN` and `GITHUB_TOKEN`, and the hook's output does not name `agent-process agent identity not set`

#### Scenario: Identity missing
- **WHEN** a session starts in a project that carries the workflow, and a condition of `manual agent-identity` fails or the mint fails
- **THEN** the env file exports nothing, the hook exits 0, and its output names `agent-process agent identity not set`, the reason and the fix

#### Scenario: Project without the block
- **WHEN** a session starts in a project without the workflow whose `openspec/config.yaml` lacks the block
- **THEN** the env file exports nothing and the output does not name `agent-process agent identity not set`

#### Scenario: Unadopted project
- **WHEN** a session starts in a project without the workflow whose `openspec/config.yaml` holds the agent-process block
- **THEN** the env file exports nothing and the output does not name `agent-process agent identity not set`
