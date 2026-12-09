## Why

Since 2026-11-28 every task row of `task-readings.csv` (PRs 529, 541, 548, 549, 551) has empty
telemetry cells, with the gap `telemetry: no token sample of <each session>` (issue 553).

**Reproduction** (this repository's Grafana Cloud stack, 2026-12-08), with PR 551's bound
sessions `b71caf90-…` and `c7d78cbc-…`:

- their `claude_code_active_time_seconds_total` series carry `job="claude-code-desktop"` and
  `type="cli"`, and no `vcs_repository_name`;
- `_START_QUERY` without `vcs_repository_name` returns a first token sample for both;
- Loki `{service_name=~"claude-code|claude-code-desktop"} | session_id=~"<both>"` over the task
  returns `api_request` 180, `tool_result` 163, `tool_decision` 163, `compaction` 2, all under
  `claude-code-desktop`, with no repository or working-directory attribute on a row;
- in the last 30 days 109 sessions exported under `claude-code-desktop`, none labelled; 15
  under `claude-code`, 9 labelled.

**Root cause.** `task_readings.py` filters every query by `vcs_repository_name="<repo>"` and
reads Loki under `service_name="claude-code"` only. Desktop-app sessions export under
`claude-code-desktop` without the project's `OTEL_RESOURCE_ATTRIBUTES`. The vendor's
[monitoring usage](https://code.claude.com/docs/en/monitoring-usage) page names only per-machine
carriers of the telemetry variables (managed settings, the shell, `~/.claude/settings.json`), so
a desktop row has no per-repository attribute to filter on.

## What Changes

- `task_readings.py` selects a task's telemetry by its bound session ids alone: the
  `vcs_repository_name` matcher leaves every query, and Loki reads both `claude-code` and
  `claude-code-desktop`.
- The compaction lookback, which tells a 0 from an absent reading, asks the stack instead of the
  repository; its gap no longer names the repository.
- The setup document records that desktop sessions carry no project label, and its queries
  follow; ADRs 0026, 0038 and 0041 get one-line amendments.

## Capabilities

### New Capabilities

### Modified Capabilities
- `measurement`: *Telemetry follows the bound sessions* counts a bound session whatever its
  labels; *Readings come from the repository's own stack* no longer requires the
  `vcs_repository_name` filter.

## Impact

- Edited: `.agent-process/scripts/task_readings.py`, `tests/agent_process/test_task_readings.py`,
  `.agent-process/docs/telemetry-measurement-setup.md`, ADRs 0026, 0038, 0041.
- Data: the five rows, re-recorded after merge by dispatching `task-readings`.
