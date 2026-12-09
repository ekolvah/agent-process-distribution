## 0. Delivery start

- [x] 0.1 Run `agent-process start_change readings-follow-desktop-sessions --planner Claude --implementer Claude` (tracking issue 553), enter the worktree it prints with `EnterWorktree`, and run every later task there; verify the branch is linked to the issue and the plan commit exists

## 1. RED

- [x] 1.1 In `tests/agent_process/test_task_readings.py` give `_Grafana` a `surface` (`"cli"` default, or `"desktop"`): `prometheus` returns nothing for a desktop surface when the query holds `vcs_repository_name`; `loki` returns nothing unless the query's `service_name` matcher matches the surface's service (`claude-code` or `claude-code-desktop`). Parametrize `test_task_pr_merged` over both surfaces (ids `cli`, `desktop`) with the same expected row, and drop its `vcs_repository_name="o/r"` assertion and that token in `test_agent_time_recorded`
- [x] 1.2 Run `agent-process check_red "tests/agent_process/test_task_readings.py::test_task_pr_merged[desktop]"`, verify it fails on the repository filter, and commit RED with the group 1 ticks

## 2. Queries

- [x] 2.1 In `.agent-process/scripts/task_readings.py` drop `vcs_repository_name="{repo}"` from `_START_QUERY` and `_ACTIVE_SERIES` and the `repo` argument of their `format` calls (design D1); set `_SELECTOR` to `{service_name=~"claude-code|claude-code-desktop"}` (D2); make the compaction gap `compactions: no compaction row in retention` (D3), and drop `repo` from `_telemetry` and `_telemetry_or_gap` if nothing else reads it; verify `python -m pytest tests/agent_process/test_task_readings.py -q`, then commit 2.1 with its tick

## 3. Docs

- [x] 3.1 In `.agent-process/docs/telemetry-measurement-setup.md` add to *Which label carries the project* that desktop-app sessions export under `claude-code-desktop` without `vcs_repository_name` (observed 2026-12-08); make the `start` and `agent_hours` rows of *Per-task readings* and both queries of *Per-task metrics* match D1–D2 (dropping the sentence "`<owner>/<repo>` is the measured repository."), and the compaction rule match D3; verify `grep -n "vcs_repository_name=\"<owner>/<repo>\"" .agent-process/docs/telemetry-measurement-setup.md` prints nothing
- [x] 3.2 Amend ADRs 0038, 0026 and 0041 per design D4, each pointing to the setup document's *Which label carries the project*; commit group 3 with its ticks

## 4. Verify

- [x] 4.1 Run `/simplify` without an argument and commit its edits
- [x] 4.2 Run `openspec validate --strict --all`
- [x] 4.3 Run the `test` that `.github/agent-process-quality.json` declares

## 5. Deliver

- [ ] 5.1 Run `agent-process archive_change readings-follow-desktop-sessions`; push and run `gh pr create --title "fix: readings-follow-desktop-sessions" --body-file <report>`. The report names issue 553 as a plain reference, carries the scenario-to-test map and the dropped guard of design D1, and names goal 1, §IV and §VII
- [ ] 5.2 Run `gh pr merge <PR> --auto --squash` and `agent-process wait_for_pr <PR>`, and handle review threads per the delivery procedure
- [ ] 5.3 After the PR merges, run `gh workflow run task-readings.yml -f pr=<N>` for 529, 541, 548, 549 and 551 one after another, waiting for each run to finish; then read `task-readings.csv` on `task-readings` once and verify the five rows have `start`, `cost_usd` and no `telemetry:` gap; report any remaining gap to the person

## Scenario → test map

| Scenario | Test |
| --- | --- |
| measurement / Session in the desktop app | `tests/agent_process/test_task_readings.py::test_task_pr_merged[desktop]` |
| measurement / Parallel session of another task | `tests/agent_process/test_task_readings.py::test_parallel_session_of_another_task` (unchanged) |
| measurement / Adopter without its stack credentials | `tests/agent_process/test_task_readings.py::test_grafana_unreachable` (unchanged; its `GRAFANA_URL` case) |
