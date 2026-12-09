## Context

Once `readings-follow-desktop-sessions` lands, what is left of ADR 0026 is the writer:
`manual.pending_attribution` feeding `init`'s `settings` step and `manual._attribution_row`, their
tests, and this repository's own value. *The installed footprint is closed* already omits `env`;
the removed requirement was its exception, and its *Fresh repository* scenario becomes the guard.

## Standard approach

- [Monitoring usage](https://code.claude.com/docs/en/monitoring-usage): carriers of the telemetry
  variables are managed settings, the shell and `~/.claude/settings.json`, and the exporter
  variables of a repository's `.claude/settings.json` are ignored; `service.name` is
  `claude-code-desktop` for Code-tab sessions; `OTEL_METRICS_INCLUDE_REPOSITORY=true` (v2.1.269+,
  off by default) attaches `vcs.repository.name`, `vcs.owner.name`, `vcs.repository.url.full` and
  `vcs.provider.name` from the session's `origin` remote. That opt-in is a per-machine setting,
  not something `init` writes into a repository; it was not exercised here (value format and
  desktop coverage unobserved), so it is named nowhere in the process.
- OpenTelemetry: a task is identified by `session.id`, which every Claude Code signal carries;
  the readings already use it (ADR 0038).

## Goals / Non-Goals

**Goals:** as the proposal's *What Changes*.

**Non-Goals:** removing a consumer's committed value (it is theirs, and removing it would be a
new write); adopting `OTEL_METRICS_INCLUDE_REPOSITORY`; ADRs other than 0026: 0037 and 0039 cite
0026 as history, which a deprecated ADR still is, and 0041's line is amended by
`readings-follow-desktop-sessions`.

## Decisions

### D1. Drop, not keep or reword

- **Keep.** Rejected: nothing reads the label and the write has a cost (proposal, *Why*).
- **Reword** the row as optional, or limited to CLI. Rejected: an optional row about a label
  nothing reads is prose for its own sake (§VII); a person who wants the label can set the
  variable on their machine without the process.
- **Drop.** Chosen. The guard lost, a wrong-repository CLI session excluded by the label, is
  already given up by `readings-follow-desktop-sessions` D1, which names its catcher.

### D2. Code that goes

In `manual.py`: `ATTRIBUTION`, `PROJECT_SETTINGS`, `Attribution`, `attribution_value`,
`_attribution_of`, `attribution`, `pending_attribution`, `_attribution_row` and its entry in the
row list, and `_settings_env`, whose only caller is `_attribution_of`. In `init.py`: the
`attribution` read and `env` merge of the `settings` step; the step otherwise compares and
writes as today, so a consumer file already in place and in another form stays a no-op.

### D3. This repository follows its consumers

The root `.claude/settings.json` drops `OTEL_RESOURCE_ATTRIBUTES` and
`TestTelemetryAttribution` goes from `tests/agent_process/test_delivery_gate_wiring.py`: the
class guards a value that the process no longer uses. `_resource_attributes`, its only helper,
goes with it; so do the harness's `ATTRIBUTION` and `project_settings`, whose callers all go.

### D4. Docs

The setup document's *Which label carries the project* shrinks to what stays true: desktop
sessions carry no project label, CLI sessions carry one only where the person sets the variable, and the readings select by session id. The *Adopters* bullet about
`OTEL_RESOURCE_ATTRIBUTES` goes. *Two failure conditions that are usually silent* keeps its
observations but loses the closing advice to check the label. ADR 0026 becomes `deprecated` with
one status line pointing to that section; no new ADR, since the decision is a removal whose
evidence lives in the proposal.

## Risks / Trade-offs

- [An adopter later wants per-project dashboards on the token series] → the person sets a
  machine-level carrier; the process offers none. Accepted: no adopter dashboard reads the label
  today.
- [A consumer's committed value keeps replacing the machine's value in CLI sessions] → the
  setup document says it can be deleted.

Rollback is a revert of the PR; no data or state migrates.
