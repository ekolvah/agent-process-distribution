## 0. Delivery start

- [x] 0.1 Run `agent-process start_change auto-add-filter-named --planner Claude --implementer Claude` (tracking issue 528), enter the worktree it prints with `EnterWorktree`, and run every later task there; verify the branch is linked to the issue and the plan commit exists

## 1. RED

- [x] 1.1 In `tests/publisher/test_init_remote.py::test_manual_actions_are_printed`, assert in both modes that the workflows row contains `is:issue,pr is:open`
- [x] 1.2 Run `agent-process check_red` on both parametrisations of `test_manual_actions_are_printed`, verify they fail because the row lacks the filter, and commit RED with the group 1 ticks

## 2. Implementation

- [x] 2.1 In `skills/agent-process/scripts/manual.py` set `WORKFLOWS["Auto-add to project"]` to `Auto-add to project (this repository, filter is:issue,pr is:open)`; verify `python -m pytest tests/publisher/test_init_remote.py -q` is green and commit with the tick

## 3. Verify

- [x] 3.1 Run `/simplify` without an argument and commit its edits
- [x] 3.2 Run `openspec validate --strict --all`
- [x] 3.3 Run the `test` that `.github/agent-process-quality.json` declares

## 4. Deliver

- [x] 4.1 Run `agent-process archive_change auto-add-filter-named`, then `gh pr create --title "fix: auto-add-filter-named" --body-file <report>`. The report names the tracking issue as a plain reference, carries the scenario-to-test map, states that a consumer which already enabled the workflow with another filter gets no row and corrects it in the UI, and names the principles it interacts with (§IV, §VII)
- [ ] 4.2 Run `gh pr merge <PR> --auto --squash`, then `agent-process wait_for_pr <PR>` and handle review threads per the delivery procedure

## Scenario → test map

| Scenario | Test |
| --- | --- |
| distribution / Manual actions | `tests/publisher/test_init_remote.py::test_manual_actions_are_printed` |
