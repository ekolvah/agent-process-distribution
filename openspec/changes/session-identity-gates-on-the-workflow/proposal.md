## Why

No session in this repository gets the GitHub App identity (ADR 0050), so `gh` runs as the
`GH_TOKEN` the environment carries — here the superseded machine account (ADR 0040), whose
READ access made `start_change` fail at `gh issue develop` (no `createLinkedBranch`).

**Reproduction.** `plugin_env.py session-start` (3.35.0) run by hand against this repository with
scratch `CLAUDE_PLUGIN_DATA`/`CLAUDE_ENV_FILE` exits 0, prints nothing and writes only
`AGENT_PROCESS_PYTHON`; the App itself mints (`agent-process app_token login
--dir <scratch>`, rc 0).

**Root cause.** `plugin_env.agent_identity` returns `None` before minting unless `_has_block`
finds `# agent-process:begin` in `openspec/config.yaml`. This repository is the plugin's source,
not an `init`-installed consumer: its config has no block. Every other hook of the App — the
`PreToolUse` `app_token pre-bash` and the `SessionEnd` `app_token end` in `hooks/hooks.json` —
gates on `.github/workflows/agent-process.yml`, which this repository carries. The two gates
disagree, and the session-start one fails silent.

## What Changes

- The session-start identity export gates on `.github/workflows/agent-process.yml` in the
  project directory, the gate of every other plugin hook
  ("Plugin hooks act only in adopted repositories"). A project that carries it either gets the
  identity or shows `agent-process agent identity not set` (§IV).
- The release-drift check keeps its gate on the config block: it reads the release the block
  records.
- ADR 0050 D3 and the skill's Install name the new gate.

## Capabilities

### New Capabilities

### Modified Capabilities
- `distribution`: "A Claude session start takes the agent's token" gates on the managed workflow
  instead of the config block.

## Impact

- Edited: `skills/agent-process/scripts/plugin_env.py` (`agent_identity` gate, module docstring)
- Edited: `tests/publisher/test_session_start.py` (marker and unadopted-project tests)
- Edited: `openspec/specs/distribution/spec.md` (by archive)
- Docs: `.agent-process/docs/adr/0050-the-agent-acts-as-a-github-app.md` (D3, Confirmation),
  `skills/agent-process/SKILL.md` (Install's identity sentence)
- Outside the repository: the person removes the old machine account's `GH_TOKEN` from
  `.claude/settings.local.json` (a local cleanup; the env file's `unset` already hides it once the
  identity exports).
