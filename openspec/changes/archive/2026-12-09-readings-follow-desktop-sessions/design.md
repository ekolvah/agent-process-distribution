## Context

`task_readings.py` selects a task's telemetry by two filters at once: the bound session ids of
the archived change's `sessions` file (ADR 0038) and the label `vcs_repository_name` (ADR 0026).
Desktop-app sessions carry no such label and export under another service name (proposal).

## Standard approach

- Claude Code's [monitoring usage](https://code.claude.com/docs/en/monitoring-usage): "All
  metrics and events share these standard attributes", among them `session.id`, on by default.
  The emitter's own session identity is on every row, and it is already the readings' join key.

## Goals / Non-Goals

**Goals:** a desktop-bound task gets every telemetry reading; the five empty rows are
re-recorded.

**Non-Goals:** what `init` writes or checks for `OTEL_RESOURCE_ATTRIBUTES` (the `settings` step
and the `manual telemetry-attribution` row): CLI sessions still carry the label, a separate
decision; dashboards other than the task-readings one.

## Decisions

### D1. A task's telemetry is selected by its session ids alone

`_START_QUERY` and `_ACTIVE_SERIES` lose `vcs_repository_name="{repo}"`; `_SELECTOR` loses
`| vcs_repository_name="{repo}"`. `type="cli"` stays: desktop active-time series carry it.

**Dropped guard.** The label proved that an event came from a process started with this
repository's project settings. The session-id input alone fails only if `sessions` names a
session of other work; `session_binding` and `archive_change` bind and copy only this issue's
sessions (`tests/publisher/test_session_binding.py::test_second_task_in_one_session`,
`::test_plan_and_implementation_in_two_sessions`). A running CLI session can be relabelled by a
settings write (setup document, *Two failure conditions that are usually silent*, *Relaunch*),
which *Risks / Trade-offs* covers.

Alternatives:
- `vcs_repository_name=~"<repo>|"`. Rejected: it admits every unlabelled row, so it excludes
  nothing the session matcher does not, while reading as a repository check.
- The label from user or managed settings. Rejected: per machine, so it would mislabel every
  other repository's desktop sessions, which ADR 0026 ranks below visibly absent.

### D2. The Loki selector names both Claude Code services

`_SELECTOR` becomes `{service_name=~"claude-code|claude-code-desktop"}`, not
`{service_name=~".+"}`: today the two are this stack's only services, but an adopter's own stack
(ADR 0041) may hold other services' logs, which the 30-day compaction lookback would scan.

### D3. The compaction lookback reads the stack, not the repository

`_COMPACTION_LOOKBACK` keeps its form over the D2 selector; its gap becomes
`compactions: no compaction row in retention`. It tells an emitter that writes compactions from
one that does not, a property of the Claude Code version rather than of the repository.

### D4. Docs follow, no new ADR

ADR 0038 already decides that the readings match the bound sessions; its *Readings* bullet gains
"and no other label". ADR 0026 gains a *Bad* consequence: desktop sessions carry no
`vcs_repository_name`, so filters on it miss them. ADR 0041's context line on adopters' labels
gains "CLI sessions only". The observation itself lives once, in the setup document's *Which
label carries the project*.

## Risks / Trade-offs

- [A bound session also worked in another repository] → its events count toward this task, as
  they already did for a labelled session; the session is the unit of the readings.
- [A CLI session relabelled mid-task by a settings write] → its active-time counter has two
  series, and `sum by (session_id) (max_over_time(…))` may over-count `agent_hours` if the
  second series continues from the process total (not observed). Accepted without a guard: it
  needs a write of `OTEL_RESOURCE_ATTRIBUTES` during the task, and desktop sessions, which carry
  no project label, cannot hit it.
