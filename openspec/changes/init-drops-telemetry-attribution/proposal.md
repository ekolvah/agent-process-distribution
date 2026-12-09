## Why

`init` writes `vcs.repository.name=<owner/repo>,…` into `env.OTEL_RESOURCE_ATTRIBUTES` of the
consumer's `.claude/settings.json` and prints a `manual telemetry-attribution` row while the value
is missing (ADR 0026). Once the change `readings-follow-desktop-sessions` (issue 553) selects a
task's telemetry by session id, nothing reads the label, and most sessions never carried it.

**Observed** (this repository's Grafana Cloud stack, 2026-12-08, 30 days):

- token series by session: 111 sessions under `job="claude-code-desktop"`, none with
  `vcs_repository_name`; 15 under `claude-code`, 9 labelled (7 `ekolvah/lampa-mediacenter`,
  2 this repository). 9 of 126 sessions carry the label.
- this planning session, a desktop session in this repository whose `.claude/settings.json`
  carries the value: `count by (job, vcs_repository_name)` of its `claude_code_token_usage_tokens_total`
  returns `{job="claude-code-desktop"}` only.
- `vcs_repository_name` has two values; `unattributed` has none, so ADR 0026's Codex route and its
  `unattributed` anomaly have no traffic.
- the 18 dashboards: the five per-task ones read `task-readings.csv` and their JSON holds no
  `vcs_repository`, `claude_code` or `service_name`; the rest are Grafana Cloud's own. The stack
  has no alert rule.
- in the repository, after issue 553, the label is read by nothing; only the writer
  (`manual.py`, `init.py`), its tests and `TestTelemetryAttribution` remain.

The vendor page (design, *Standard approach*) does not name `OTEL_RESOURCE_ATTRIBUTES` among
the repository-settings variables it ignores, so the desktop gap rests on the observation above.

The write has a cost the label no longer pays for: the settings value replaces the machine's
own `OTEL_RESOURCE_ATTRIBUTES` in the repository's CLI sessions (ADR 0026, *Bad*), and the row
asks the person to commit a value nothing reads.

## What Changes

- `init`'s `settings` step stops writing `env.OTEL_RESOURCE_ATTRIBUTES`; its other writes stay.
- `init` stops printing the `manual telemetry-attribution` row.
- A consumer's existing value is left as it is (spec delta, *Migration*).
- This repository's own `.claude/settings.json` drops the value, and
  `TestTelemetryAttribution` goes.
- The setup document's *Which label carries the project* and the adopter step lose the
  attribution; ADR 0026 becomes `deprecated`.

Depends on `readings-follow-desktop-sessions`: it starts after that change is merged.

## Capabilities

### New Capabilities

### Modified Capabilities
- `distribution`: *Init writes the telemetry attribution* is removed; *Manual rows follow
  observed state* no longer names the consumer's `env.OTEL_RESOURCE_ATTRIBUTES`.

## Impact

- Edited: `skills/agent-process/scripts/init.py`, `skills/agent-process/scripts/manual.py`,
  `tests/publisher/test_init_config.py`, `tests/publisher/test_init_remote.py`,
  `tests/publisher/init_harness.py`, `tests/publisher/conftest.py`,
  `tests/agent_process/test_delivery_gate_wiring.py`, `.claude/settings.json`.
- Removed: `tests/publisher/test_init_attribution.py`.
- Docs: `.agent-process/docs/telemetry-measurement-setup.md`,
  `.agent-process/docs/adr/0026-project-attribution-rides-the-telemetry-resource-attributes.md`.
- Consumers: no data or dashboard changes.
