## MODIFIED Requirements

### Requirement: Telemetry follows the bound sessions
The telemetry readings of a task SHALL count only the events whose `session_id` is one of
the sessions its archived change records, whatever their other resource labels. They SHALL
cover the time from the first token sample of those sessions to `merged_at`.

#### Scenario: Parallel session of another task
- **WHEN** a session not recorded by the change sends `api_request` events inside the
  task's window
- **THEN** those events add nothing to the row's `cost_usd` or `api_requests`

#### Scenario: Session in the desktop app
- **WHEN** a bound session's telemetry carries `service_name` `claude-code-desktop` and no
  `vcs_repository_name`
- **THEN** the row's `start`, `hours`, `agent_hours`, `cost_usd`, counts and `compactions`
  count that session, and `gap` does not name it

### Requirement: Readings come from the repository's own stack
The telemetry readings of a repository's row SHALL be queried from the Grafana at that
repository's `GRAFANA_URL` variable with its `GRAFANA_SERVICE_ACCOUNT_TOKEN` secret.

#### Scenario: Adopter without its stack credentials
- **WHEN** a task PR is merged in a repository whose `GRAFANA_URL` variable is unset
- **THEN** that repository's row has empty telemetry cells, its `gap` names the unset
  `GRAFANA_URL`, and the run fails
