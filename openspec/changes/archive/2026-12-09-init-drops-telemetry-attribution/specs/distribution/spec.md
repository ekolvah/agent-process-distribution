## MODIFIED Requirements

### Requirement: Manual rows follow observed state
A dry-run and a confirmed run SHALL end their output with the `manual` rows, classified after
the run's writes from reads that write nothing, and SHALL omit a row whose target state is
observed. A row whose state `init` cannot read SHALL be printed with `(cannot read: <reason>)`,
and a failed read SHALL NOT change the run's exit code.

#### Scenario: Observed done
- **WHEN** a run meets the secrets `CLAUDE_CODE_OAUTH_TOKEN` and `GRAFANA_SERVICE_ACCOUNT_TOKEN` and the variable `GRAFANA_URL` set, the marketplace at `stable` with auto-update and the plugin installed at user scope, this clone's pre-push hook installed by pre-commit, the default branch requiring both process checks, this clone's settings carrying `env.GH_TOKEN`, the repository allowing auto-merge, and a linked private Project with the required workflows enabled and Area options other than the template's
- **THEN** its output carries no `manual` row

#### Scenario: Unreadable state
- **WHEN** the read of the secret names fails, or a machine plugin file is not the JSON shape `init` reads
- **THEN** the run exits as it would otherwise, and the row of that state is printed with `(cannot read: <reason>)`

## REMOVED Requirements

### Requirement: Init writes the telemetry attribution
**Reason**: Nothing reads `vcs_repository_name` once the task readings select by session id, and
desktop-app sessions never carried it.
**Migration**: None. A consumer's committed `env.OTEL_RESOURCE_ATTRIBUTES` stays until the person
deletes it; `init` neither reads nor removes it.
