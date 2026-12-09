# Agent telemetry measurement setup

**Question this document answers:** how agent token usage is exported, where it
lands, which labels identify the project and the task it was spent on, and how one
task's time to merge, agent working time, review rounds, cost, failed and denied calls and compactions are
recorded.

This is the owner-side setup that the token-efficiency measurement depends on.
Every claim below was observed, not read out of vendor documentation, and the
claims that contradict the documentation are marked.

## What exports what

| Route | Switch | Lands in | Token categories |
| --- | --- | --- | --- |
| Metrics, logs | `CLAUDE_CODE_ENABLE_TELEMETRY=1` plus the `OTEL_EXPORTER_OTLP_*` transport variables | Grafana Cloud: `claude_code_token_usage_tokens_total`, Loki | `type` ∈ `input` / `output` / `cacheRead` / `cacheCreation` |
| Traces (beta) | the trace variables in user settings (below) | Langfuse, through the local Alloy collector | usage details `input` / `output` / `input_cached_tokens` / `input_cache_creation` |

Metrics and logs push OTLP straight to Grafana Cloud: metrics to the Prometheus
datasource, logs to the Loki datasource. The non-secret transport variables (switch,
exporters, endpoint, protocol, temporality, intervals) live in the `env` block of the
owner's user-level `~/.claude/settings.json`, beside the trace and content variables:

```
CLAUDE_CODE_ENHANCED_TELEMETRY_BETA=1
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://127.0.0.1:4318/v1/traces
OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf
OTEL_LOG_USER_PROMPTS=1
OTEL_LOG_TOOL_DETAILS=1
OTEL_LOG_TOOL_CONTENT=1
```

The signal-specific traces endpoint overrides the shared Grafana endpoint for traces only.
Every Claude Code session on the host reads these, whatever its repository, so every
session sends traces. The decision is in
[ADR 0039](adr/0039-every-session-sends-traces.md).

The service-account token stays in the
owner's Windows User-scope environment as `OTEL_EXPORTER_OTLP_HEADERS`, and an
`otelHeadersHelper` script in the same settings file reads it from there. The token and
the Langfuse keys are deliberately absent from this repository — nothing here reads
them, and nothing here should print them.

**Observed on Claude Code 2.1.296:** sessions spawned by the VS Code extension do not
inherit `OTEL_EXPORTER_OTLP_ENDPOINT` or the headers from the User-scope environment,
while the exporter switches still arrive. Without an endpoint the exporter falls back to
`localhost:4318`, where the traces-only Alloy (below) answers metrics and logs with
`404 page not found`, so no token series lands. That is why the transport is set in
settings rather than in the environment.

**Diagnose from the extension log, not from the Bash tool.** The Bash tool's environment
lacks every `OTEL_*` variable, even one set in settings `env`, so `env | grep OTEL` says
nothing about the session process. The log
`%APPDATA%/Code/logs/<latest>/window1/exthost/Anthropic.claude-code/Claude VSCode.log`
carries one `[3P telemetry] getOtlpReaders: … endpoint=…` line per session and then
`First metrics export: SUCCESS` or `FAILED (<reason>)`.

Dashboards are referred to by UID rather than by URL, for the same reason:
`aqxk4q`.

The decision and the gate readings are in
[ADR 0037](adr/0037-one-emitter-feeds-both-telemetry-backends.md).

## Which label carries the project

`.claude/settings.json` sets `OTEL_RESOURCE_ATTRIBUTES` to a comma-joined
`key=value` list:

```
vcs.repository.name=<owner>/<repository>,vcs.repository.url.full=https://github.com/<owner>/<repository>
```

Each adoption carries its own value, never this repository's. `init`'s `settings` step
writes it when nothing is lost: the file is absent, or is in the form `init` writes and sets
no such variable, and neither `init`'s environment nor `~/.claude/settings.json` sets one.
Otherwise, while the value does not name the repository, `init` prints a
`manual telemetry-attribution` row with the value and the reason it left it.
The URL pair is omitted when the repository has no canonical GitHub URL;
a guessed one is worse than an absent one.

`vcs.repository.name` and `vcs.repository.url.full` are documented OpenTelemetry
registry attributes, not invented keys. The identifying attributes
`service.namespace` and `service.instance.id` were rejected as the project carrier: the
OTLP-to-Prometheus translation folds them into `job` and `instance`, which would
orphan the series already accumulated under `job="claude-code"`.

**Observed, not assumed:** the dotted keys survive the translation as
`vcs_repository_name` and `vcs_repository_url_full`, and they arrive **as labels
on the token series**, not only on `target_info`. All four `type` values carry
them. A Prometheus query filtered on this project's value returns the token
series; the same query with another project's value returns nothing.

In Loki the pairs ride as **per-entry structured metadata**, not as indexed
stream labels — `service_name` is the only indexed label — so a Loki query must
select on `service_name` first and filter on the project afterwards.

**Desktop sessions carry no project label** (observed 2026-12-08): a session of the Claude
desktop app exports under `service_name` and `job` `claude-code-desktop`, without
`vcs_repository_name`, because the project's `env` does not reach its exporter. The per-task
readings therefore select by session id alone.

The carrier is a **list from the first commit** on purpose. `OTEL_RESOURCE_ATTRIBUTES`
is one string with no merge semantics.

## Which labels carry the task

A task's telemetry is that of the Claude Code sessions bound to its issue, found by
`session_id`. **Observed:** every Loki event carries the structured metadata `session_id`
and every token series the label `session_id`, equal to the session id that a script reads
as `CLAUDE_CODE_SESSION_ID`.

`finish_propose`, `start_change` and `archive_change` bind the running session to the
change's issue in the clone's ledger `<git common dir>/agent-process/sessions`, one line
`<session-id> <issue>` per binding. One session leads one task: a session bound to another
issue exits 2 before the script's first side effect, with

```
session <id> already leads issue-<A>; open a new session for issue-<B>
```

Open a new session for the new task. Without `CLAUDE_CODE_SESSION_ID` each script prints
`session not bound: CLAUDE_CODE_SESSION_ID is unset` and goes on. `archive_change` writes
the issue's sessions into the change's `sessions` file, which the archive carries to the
[per-task readings](#per-task-readings); a session that starts after the archive is not
counted.

A task's traces are the Langfuse sessions of the same ids. **Observed:** every span carries
`session.id`, and Langfuse sets the observation's `sessionId` from it with no transform. Each
interaction is its own trace, and the session groups them.

## Traces through Alloy to Langfuse

Local Grafana Alloy listens on `127.0.0.1:4318` with a traces-only pipeline. Its
configuration lives on the owner's machine, outside this repository: it is host state,
not project state, and a consumer of this template must not inherit it. Changing it is
an owner decision each time. The pipeline, without secrets:

```alloy
otelcol.receiver.otlp "claude_code" {
  http { endpoint = "127.0.0.1:4318" }
  output { traces = [otelcol.processor.transform.langfuse.input] }
}

otelcol.processor.transform "langfuse" {
  error_mode = "ignore"
  trace_statements {
    context    = "span"
    statements = [
      `set(span.attributes["langfuse.observation.usage_details"], Concat(["{\"input\":", span.attributes["input_tokens"], ",\"output\":", span.attributes["output_tokens"], ",\"input_cached_tokens\":", span.attributes["cache_read_tokens"], ",\"input_cache_creation\":", span.attributes["cache_creation_tokens"], "}"], "")) where span.attributes["input_tokens"] != nil and span.attributes["output_tokens"] != nil and span.attributes["cache_read_tokens"] != nil and span.attributes["cache_creation_tokens"] != nil`,
      `replace_all_patterns(span.attributes, "value", "(glc_|glsa_|sk-lf-|sk-ant-|gh[opsu]_|github_pat_)[A-Za-z0-9_+/=-]+", "<masked>")`,
    ]
  }
  trace_statements {
    context    = "spanevent"
    statements = [
      `replace_all_patterns(spanevent.attributes, "value", "(glc_|glsa_|sk-lf-|sk-ant-|gh[opsu]_|github_pat_)[A-Za-z0-9_+/=-]+", "<masked>")`,
      `set(span.attributes["langfuse.observation.output"], spanevent.attributes["output"]) where spanevent.name == "tool.output" and spanevent.attributes["output"] != nil`,
      `set(span.attributes["langfuse.observation.output"], spanevent.attributes["content"]) where spanevent.name == "tool.output" and spanevent.attributes["content"] != nil`,
      `set(span.attributes["langfuse.observation.output"], spanevent.attributes["diff"]) where spanevent.name == "tool.output" and spanevent.attributes["diff"] != nil`,
    ]
  }
  output { traces = [otelcol.processor.batch.langfuse.input] }
}

otelcol.processor.batch "langfuse" {
  output { traces = [otelcol.exporter.otlphttp.langfuse.input] }
}

otelcol.auth.basic "langfuse" {
  username = sys.env("LANGFUSE_PUBLIC_KEY")
  password = sys.env("LANGFUSE_SECRET_KEY")
}

otelcol.exporter.otlphttp "langfuse" {
  client {
    endpoint = "https://cloud.langfuse.com/api/public/otel"
    auth     = otelcol.auth.basic.langfuse.handler
    headers  = { "x-langfuse-ingestion-version" = "4" }
  }
}
```

Alloy runs as the automatic Windows service of its installer, under `LocalSystem`, with
`/CONFIG` pointing at this file. The service reads the two Langfuse keys from its
`Environment` value under `HKLM\Software\GrafanaLabs\Alloy`, restarts after a crash
(`sc.exe failure`), and logs to the Application event log under the source Alloy. After an
edit, `POST http://127.0.0.1:12345/-/reload` answers `config reloaded` without elevation.

**Observed, against the documentation's suggestion:** Langfuse reads
`gen_ai.usage.input_tokens` as including the cached tokens and subtracts them, so an
Anthropic request with cache reads shows input 0. The flat `usage_details` JSON is
stored verbatim.

The three content variables put prompt text, tool input and tool output on the spans. The
transform masks the token shapes above in span and span event attributes before export.
Tool output arrives as the span event `tool.output`, which Langfuse drops, so the transform
copies its `output` (Bash), `content` (Read, Write) or `diff` (Edit) into the observation
output. A failed call emits no `tool.output` and has no output. Model responses do not reach
Langfuse: they come only with detailed beta tracing, which reroutes logs as well.

`OTEL_LOG_USER_PROMPTS` and `OTEL_LOG_TOOL_DETAILS` also fill the log events, so Loki receives
prompts, responses (`assistant_response`) and tool input of every repository on the host,
unmasked. Tool output goes to spans only.

**Observed:** with Alloy unreachable a session runs normally; its debug log has one
`[3P telemetry] First traces export: FAILED (…)` line, its metrics and logs arrive, and its
spans are lost.

## Per-session totals

The total of one token field for one session, or for one task with
`session_id=~"<a>|<b>"` of its bound sessions, as an instant query over a range that covers
them:

```logql
sum(sum_over_time(
  {service_name="claude-code"} | session_id="<id>" | event_name="api_request"
  | unwrap <field> [$__range]))
```

with `<field>` one of `input_tokens`, `output_tokens`, `cache_read_tokens` and
`cache_creation_tokens`. The events are per request, so a resumed process, which restarts
the cumulative token counter, loses nothing here. For the same session, the Langfuse usage
details `input`, `output`, `input_cached_tokens` and `input_cache_creation` summed over its
generations equal these totals (observed). A window where they differ points at a
trace-schema change of the beta.

## Per-task readings

The `task-readings` workflow records one row per merged task PR in `task-readings.csv` on
the unprotected branch `task-readings`, read at
`https://raw.githubusercontent.com/<owner>/<repo>/task-readings/task-readings.csv`. The
first run of a repository without that branch creates it, holding only the file. A PR is a
task when its head branch names a change archived on the default branch as
`YYYY-MM-DD-<change>`; any other PR, a release PR among them, leaves the file unchanged. A row
is upserted by `pr`, and `gh workflow run task-readings.yml -f pr=<number>` records a PR again.
The workflow calls `reusable-task-readings.yml`, which runs
`.agent-process/scripts/task_readings.py` from this repository at the called commit over the
caller's default branch; the caller passes its repository variable `GRAFANA_URL` and secret
`GRAFANA_SERVICE_ACCOUNT_TOKEN`.

| Column | Source |
| --- | --- |
| `task_id` | `issue-<N>`, the tracking token of the archived `tasks.md` |
| `start` | The earliest first token sample of the bound sessions, at merge time: `min by (session_id) (min_over_time(timestamp(claude_code_token_usage_tokens_total{session_id=~"<a>\|<b>"})[30d:1m]))` |
| `merged_at`, `lines` | `gh pr view`; lines are additions plus deletions, plan artifacts included |
| `hours` | `merged_at` minus `start` |
| `agent_hours` | The bound sessions' `type="cli"` (tool execution and AI responses) active time over `start` to `merged_at`, at merge time: with `S` = `claude_code_active_time_seconds_total{session_id=~"<a>\|<b>",type="cli"}[<window>s]`, `sum by (session_id) (max_over_time(S)) and on (session_id) (sum by (session_id) (resets(S)) == 0)`, summed. A session with a token sample that is missing from the answer (its counter reset, or it has no active-time sample) leaves the cell empty under `agent_hours: no reset-free active time of <id>` |
| `plan_rounds` | `round` of the archived `architect-review.json` |
| `code_rounds` | Distinct heads in the review job's `Reviewed head SHA:` comments; one round is no rework |
| `cost_usd`, `api_requests`, `failed`, `denied`, `compactions` | The [Per-task metrics](#per-task-metrics) queries over `start` to `merged_at`, by the zero-versus-missing rules there |

A reading that cannot be taken leaves its cell empty and names its cause in `gap`, as
`<reading>: <cause>` joined by `; `; an empty cell is never 0. A row with a gap is still
written, and its run ends red. A failure before the task is known, such as `gh` failing,
writes no row. A change without a `sessions` file, or with no id in it, has all its
telemetry readings empty under `telemetry: no bound session`, and Grafana is not queried.
A bound session with no token sample is named as `telemetry: no token sample of <id>`. A
review archived before `round` existed leaves `plan_rounds` empty.

The first run on a file with an earlier header rewrites the header to the current columns;
earlier rows keep their shared columns. Grafana keeps about 14 days of samples, so a PR
recorded later than that has no start.

Dashboard `aqxk4q` (*Per-task delivery*) shows these columns per task and by merge time,
and reads nothing else, so a column change here changes it too. It is the render of the
plugin's `templates/per-task-dashboard.json` for this repository
([ADR 0042](adr/0042-the-per-task-dashboard-renders-for-a-list-of-repositories.md)): an edit
goes into the template, and `aqxk4q` is re-imported from
`agent-process dashboard ekolvah/agent-process-distribution` over its UID, or the next
import drops the edit. In the table, `task_id` links to the task's issue. The compactions
and failed-plus-denied panels also draw the count per 100 `api_requests` on a right axis;
the table keeps the counts.

### Adopters

A repository with the process installed records its own tasks into its own `task-readings`
branch, from its own Grafana stack; nothing reaches this repository or `aqxk4q`
([ADR 0041](adr/0041-adopters-record-task-readings-in-their-own-stack.md)). `init` renders
the caller `.github/workflows/task-readings.yml`, pinned to the release. The person:

- exports the sessions to their own stack from the `env` block of their user-level
  `~/.claude/settings.json`, as in [What exports what](#what-exports-what);
- gets `OTEL_RESOURCE_ATTRIBUTES` in the repository's `.claude/settings.json` from `init`'s
  installation PR, or does its `manual telemetry-attribution` row, as in
  [Which label carries the project](#which-label-carries-the-project);
- does the `manual task-readings` row of `init`, printed only for what `init` could not set
  up from the machine's `grafana` MCP server, with the reason
  ([ADR 0048](adr/0048-init-sets-up-task-readings-from-the-grafana-mcp-config.md)): the
  `GRAFANA_URL` variable and the `GRAFANA_SERVICE_ACCOUNT_TOKEN` secret of that stack, and the
  per-task dashboard;
- for one dashboard holding several repositories' tasks, runs
  `agent-process dashboard <owner/repo> <owner/repo>… > per-task.json` and imports the file in
  that stack's Grafana (Dashboards → New → Import), choosing its Infinity datasource. Every
  panel gets one query per listed repository and a `repository` column.

The script queries the datasource UIDs `grafanacloud-prom` and `grafanacloud-logs` of Grafana
Cloud; another stack gets a `telemetry: Grafana query failed: …` gap. Recording works in a
private repository; the dashboard reads the CSV over `raw.githubusercontent.com` without a
token, so a private repository's query fails with 404 beside the other repositories' rows.

## Per-task metrics

A task's cost, failed and denied tool calls, and context compactions come from two Loki
queries, run in Explore over a time range that covers the task's sessions. Every event
attribute is per-entry structured metadata, so label filters and `unwrap` read it with no
parser stage.

```logql
# Cost in USD
sum(sum_over_time(
  {service_name=~"claude-code|claude-code-desktop"}
  | session_id=~"<a>|<b>" | event_name="api_request"
  | unwrap cost_usd [$__range]))

# Counts
sum by (event_name, success, decision) (count_over_time(
  {service_name=~"claude-code|claude-code-desktop"}
  | session_id=~"<a>|<b>"
  | event_name=~"api_request|tool_result|tool_decision|compaction" [$__range]))
```

`<a>|<b>` are the ids of the change's `sessions` file. A parallel session of another task
is not in it, so it is not counted.

`$__range` is the whole selected range, so run them as instant queries; an hourly range
query takes `[1h]` instead, or each step counts the whole range again.

- **Failed** is the `tool_result` row with `success="false"`. The event also carries an
  `error_type`.
- **Denied** is the `tool_decision` row with `decision="reject"`, from any `source`
  (`hook`, `config`, `user`). A rejected call emits no `tool_result`, so failed and
  denied are disjoint and add up to the failed-plus-denied count.
- **Compactions** is the sum of the `compaction` rows, which split by the event's own
  `success`. The event also carries `trigger`, `pre_tokens` and `post_tokens`.
- **Cost** is read from the events, not from `claude_code_cost_usage_USD_total`: the
  counter loses a reset process's cost, the events do not. Subagent requests are
  `api_request` events of the same session and are included.

**Observed:** `cost_usd` prices the cache write at the 1-hour rate (2× input) that the
sessions use, not at the 5-minute rate. Checked on one request with Claude Code 2.1.296;
repeat the check on a newer version before relying on it.

An absent row is a zero only when its field is shown to exist. The `success="true"` and
`decision="accept"` rows show it for failed and denied, and a row with an empty field
means a rename. A compaction has no such companion: a missing `compaction` row is 0 only
if the counts query over the whole Loki retention returns some `compaction` row of the
stack; otherwise the reading is missing. A task with no cost row exported nothing
and is recorded as missing, not as zero.

A window is rejected when the [Per-session totals](#per-session-totals) comparison differs
for some type.

Loki keeps about 31 days of events: read a task within that time after its last
session.

## Two failure conditions that are usually silent

The vendor documentation names two conditions under which a settings `env` block
does not take effect. Both were exercised on Claude Code 2.1.265 / 2.1.268, and
**neither reproduced**:

- **Relaunch.** A session that was already running when the settings file was
  written picked up the new value, and picked up a second value after a second
  write — two distinct label values matching the two writes, with no relaunch.
- **Folder trust.** A settings `env` block in a directory Claude Code had never
  run in before was applied by a headless run. The interactive first-run trust
  prompt was not exercised, so that half remains untested.

Record both as *not reproduced here*, not as *does not apply*. A reader on a
different version must check rather than rely on either direction. The direction
that matters for a mistake is cheap to check: query the token series for
`vcs_repository_name` and see whether the current project's value is present.

**Precedence is observed, and it is the sharp edge for an adopter.** With a
settings `env` value and an inherited process-environment value of the same
variable set at the same time, the **settings value wins outright**: the
process-environment value appears nowhere in the telemetry. A settings-level
`OTEL_RESOURCE_ATTRIBUTES` therefore *replaces* an adopter's own resource-attribute
set rather than adding to it. An adopter who already sets that variable loses
their attributes silently once the process writes the settings value, and must
fold their own pairs into that value by hand.
