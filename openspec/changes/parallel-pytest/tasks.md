## 0. Delivery start

- [x] 0.1 Run `agent-process start_change parallel-pytest --planner Claude --implementer Claude` (tracking issue 544), enter the worktree it prints with `EnterWorktree`, and run every later task there; verify the branch is linked to the issue and the plan commit exists

## 1. RED

- [ ] 1.1 In `tests/agent_process/test_ci_check.py`, class `TestProductScopeExcludesProcessPaths`, add `test_every_pytest_pass_runs_in_parallel`: with `_run` captured, `ci_check.check_pytest()` yields two commands and each carries `-n auto` (their other arguments stay covered by `test_bare_pytest_pass_ignores_the_process_paths`)
- [ ] 1.2 Run `agent-process check_red` on that test, verify it fails because no command carries `-n`, and commit RED with the group 1 ticks

## 2. Implementation

- [ ] 2.1 Add `pytest-xdist` to `.agent-process/requirements-dev.in` and `pytest-xdist==3.8.0` beside the other top-level pins in `.agent-process/requirements-dev.txt` (design Decision 2); verify `python .agent-process/scripts/ci_check.py --only requirements` and `--only pip-audit-dev` pass, then install it with the declared `setup`
- [ ] 2.2 In `ci_check.check_pytest` add `-n auto` to both pytest commands (design Decision 1); verify `python -m pytest -c .agent-process/pyproject.toml tests/agent_process/test_ci_check.py -q` is green. Commit 2.1–2.2 with their ticks

## 3. Verify

- [ ] 3.1 Run `/simplify` without an argument and commit its edits
- [ ] 3.2 Run `openspec validate --strict --all`
- [ ] 3.3 On Windows run the `test` that `.github/agent-process-quality.json` declares and record the wall time of its two pytest passes beside the 22 s + 673 s before (proposal.md, Why); verify it is green and a few minutes at most

## 4. Deliver

- [ ] 4.1 Run `agent-process archive_change parallel-pytest`, then `gh pr create --title "fix: parallel-pytest" --body-file <report>`. The report names the tracking issue as a plain reference, gives the root cause with the before and after timings (proposal.md, Why; task 3.3), carries the scenario-to-test map, states design **Risks**, and names the principles it touches (§V, §VII, goal 1)
- [ ] 4.2 Run `gh pr merge <PR> --auto --squash`, then `agent-process wait_for_pr <PR>` and handle review threads per the delivery procedure

## Scenario → test map

| Scenario | Test |
| --- | --- |
| implementation / Pytest passes | `tests/agent_process/test_ci_check.py::TestProductScopeExcludesProcessPaths::test_every_pytest_pass_runs_in_parallel`; live: task 3.3 timing and the pre-push of task 4.1 |
