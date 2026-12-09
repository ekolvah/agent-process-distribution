## 0. Delivery start

- [x] 0.1 Run `agent-process start_change readings-dispatch-number-input --planner Claude --implementer Claude` (tracking issue 556), enter the worktree it prints with `EnterWorktree`, and run every later task there; verify the branch is linked to the issue and the plan commit exists

## 1. RED

- [x] 1.1 In `tests/publisher/test_init.py::test_task_readings_caller_render` expect `pr` to be `${{ fromJSON(format('{0}', github.event.pull_request.number || inputs.pr)) }}` (design D1)
- [x] 1.2 Run `agent-process check_red tests/publisher/test_init.py::test_task_readings_caller_render`, verify it fails on the `with` assertion, and commit RED with the group 1 ticks

## 2. Caller

- [x] 2.1 Make `pr` of `skills/agent-process/templates/task-readings.yml` (with the template's `$$` escape) and of `.github/workflows/task-readings.yml` match D1; verify `python -m pytest tests/publisher/test_init.py -q`, then commit 2.1 with its tick

## 3. Verify

- [ ] 3.1 Run `/simplify` without an argument and commit its edits
- [ ] 3.2 Run `openspec validate --strict --all`
- [ ] 3.3 Run the `test` that `.github/agent-process-quality.json` declares

## 4. Platform check

- [ ] 4.1 Push the branch, run `gh workflow run task-readings.yml --ref readings-dispatch-number-input -f pr=529` (design D2) and wait for it with `gh run watch <id> --exit-status`; verify its `record` job ran the script (no `Unexpected value` annotation) and row 529 of `task-readings.csv` on `task-readings` was rewritten; a red run from a `telemetry:` gap is reported to the person, not taken as a failure of D1

## 5. Deliver

- [ ] 5.1 Run `agent-process archive_change readings-dispatch-number-input`; push and run `gh pr create --title "fix: readings-dispatch-number-input" --body-file <report>`. The report names the tracking issue as a plain reference, carries the run of 4.1 and the merged-PR risk of the design, and names goal 1 and §V
- [ ] 5.2 Run `gh pr merge <PR> --auto --squash` and `agent-process wait_for_pr <PR>`, and handle review threads per the delivery procedure
- [ ] 5.3 After the PR merges, verify this PR's `pull_request` run of `task-readings.yml` succeeds; then run `gh workflow run task-readings.yml -f pr=<N>` for 541, 548, 549 and 551 one after another, waiting for each run to finish; read `task-readings.csv` on `task-readings` once and report each of the five rows' `start`, `cost_usd` and any remaining gap to the person

## Scenario → test map

| Scenario | Test |
| --- | --- |
| n/a (`skip_specs`) | existing `distribution / Task-readings caller render`: `tests/publisher/test_init.py::test_task_readings_caller_render` |
