## 0. Delivery start

- [x] 0.1 Once `readings-follow-desktop-sessions` is merged, run `agent-process start_change init-drops-telemetry-attribution --planner Claude --implementer Claude` (tracking issue 554), enter the worktree it prints with `EnterWorktree`, and run every later task there; verify the branch is linked to the issue and the plan commit exists

## 1. RED

- [x] 1.1 In `tests/publisher/test_init_remote.py::test_installed_footprint_is_closed` expect `settings == fresh_settings()` (no `env`); in `tests/publisher/test_init_config.py::test_update_keeps_consumer_bytes` seed `env.OTEL_RESOURCE_ATTRIBUTES` naming another repository into the four-space file, so the test pins that a consumer's value is left byte-for-byte and prints no row (spec delta, *Migration*), and drop the attribution from its docstring
- [x] 1.2 Run `agent-process check_red "tests/publisher/test_init_remote.py::test_installed_footprint_is_closed" "tests/publisher/test_init_config.py::test_update_keeps_consumer_bytes"`, verify the first fails on the extra `env` and the second on the printed `manual telemetry-attribution` row, and commit RED with the group 1 ticks

## 2. Code and tests

- [x] 2.1 Remove from `skills/agent-process/scripts/manual.py` and `init.py` what design D2 lists; verify `grep -ni "attribution\|PROJECT_SETTINGS\|_settings_env" skills/agent-process/scripts/manual.py skills/agent-process/scripts/init.py` prints nothing
- [x] 2.2 Delete `tests/publisher/test_init_attribution.py`; in `test_init_remote.py` drop the `project_settings` line of `test_observed_manual_rows_are_omitted`, the `project-settings-shape` and `project-settings-value` cases of `UNREADABLE`, and `telemetry-attribution` from `user-settings-malformed`; drop the harness items of design D3 and the `OTEL_RESOURCE_ATTRIBUTES` line and clause of `conftest.py::_no_session`
- [x] 2.3 Drop `OTEL_RESOURCE_ATTRIBUTES` from the root `.claude/settings.json`, and `_resource_attributes` and `TestTelemetryAttribution` from `tests/agent_process/test_delivery_gate_wiring.py` (design D3); verify `python -m pytest tests/publisher tests/agent_process/test_delivery_gate_wiring.py -q`, then commit group 2 with its ticks

## 3. Docs

- [x] 3.1 In `.agent-process/docs/telemetry-measurement-setup.md` apply design D4 to *Which label carries the project*, *Adopters* and *Two failure conditions that are usually silent*, saying a consumer's committed value can be deleted; verify `grep -n "OTEL_RESOURCE_ATTRIBUTES\|telemetry-attribution" .agent-process/docs/telemetry-measurement-setup.md` leaves no line saying `init` writes or asks for the value
- [x] 3.2 Set ADR 0026 to `status: "deprecated"` with one status line pointing to the setup document's *Which label carries the project* (design D4); commit group 3 with its ticks

## 4. Verify

- [x] 4.1 Run `/simplify` without an argument and commit its edits
- [x] 4.2 Run `openspec validate --strict --all`
- [ ] 4.3 Run the `test` that `.github/agent-process-quality.json` declares

## 5. Deliver

- [ ] 5.1 Run `agent-process archive_change init-drops-telemetry-attribution`; push and run `gh pr create --title "fix: init-drops-telemetry-attribution" --body-file <report>`. The report names the tracking issue as a plain reference, carries the scenario-to-test map and the guard given up in design D1, and names goal 1 and §VII
- [ ] 5.2 Run `gh pr merge <PR> --auto --squash` and `agent-process wait_for_pr <PR>`, and handle review threads per the delivery procedure

## Scenario → test map

| Scenario | Test |
| --- | --- |
| distribution / Observed done | `tests/publisher/test_init_remote.py::test_observed_manual_rows_are_omitted` (no attribution seeded) |
| distribution / Unreadable state | `tests/publisher/test_init_remote.py::test_unreadable_manual_state_is_printed` (project-settings cases removed) |
| distribution / Init writes the telemetry attribution (removed) | `tests/publisher/test_init_remote.py::test_installed_footprint_is_closed` (scenario *Fresh repository* of *The installed footprint is closed*: no `env` written) |
| distribution / Init writes the telemetry attribution, *Migration* (removed) | `tests/publisher/test_init_config.py::test_update_keeps_consumer_bytes` (a consumer's value left byte-for-byte) |
