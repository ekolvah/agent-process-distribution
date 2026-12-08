## Context

`plugin_env.main` runs `release_drift` and `agent_identity`, both behind `_has_block`; the other
App hooks gate on the workflow (see proposal).

## Standard approach

none found: the spec already names `.github/workflows/agent-process.yml` as the adoption marker
for every tool hook ("Plugin hooks act only in adopted repositories").

## Goals / Non-Goals

**Goals:** one adoption gate for every App hook.

**Non-Goals:** editing the person's `.claude/settings.local.json`.

## Decisions

- **D1 — `agent_identity` gates on `.github/workflows/agent-process.yml`.** It replaces
  `_has_block` there with `os.path.isfile` of the workflow under the project directory (as `edit_lint`),
  before `import app_token`; the `try/except` around the old read goes, as `os.path.isfile`
  never raises. Alternatives: add the block to this repository's config (rejected: the block is
  `init`'s managed output for consumers, and the markers would still disagree in any repository
  with one and not the other); gate the `pre-bash`/`end` hooks on the block (rejected: moves
  the hook commands and the "adopted repositories" requirement to a marker the source repository
  lacks).
- **D2 — no new check.** With D1, every failure where the workflow exists already reaches
  `export_identity`'s marker.
- **D3 — `release_drift` keeps `_has_block`.** It reads the release the block records.

Lost proof: none — `init` installs the workflow in every consumer, so consumers keep the export.

## Risks / Trade-offs

- A repository that copied `agent-process.yml` without the App now sees the identity marker at
  each session start; its `pre-bash` hook already ran there (§IV).
- Rollback: revert the gate; no state or migration.
