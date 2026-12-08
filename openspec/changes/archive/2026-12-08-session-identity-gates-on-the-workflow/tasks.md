## 0. Delivery start

- [x] 0.1 Run `agent-process start_change session-identity-gates-on-the-workflow --planner Claude --implementer Claude` (tracking issue 550), enter the worktree it prints with `EnterWorktree`, and run every later task there; verify the branch is linked to the issue and the plan commit exists

## 1. RED

- [x] 1.1 In `tests/publisher/test_session_start.py` change `test_session_start_reports_the_marker` to a project that carries the workflow (`lint_harness.ADOPTION_MARKER`, written as `test_plugin.py` does) and an `openspec/config.yaml` without the block (this repository's shape); add `test_session_start_skips_identity_in_an_unadopted_project`: as `test_session_start_skips_identity_outside_the_block`, but its project has a config with the block (`_config_block(CURRENT)`) and no workflow
- [x] 1.2 Run `agent-process check_red` on both tests, verify each fails on the identity marker (absent in the first, present in the second), and commit RED with the group 1 ticks

## 2. Implementation

- [x] 2.1 Per design D1–D3, gate `plugin_env.agent_identity` on `os.path.isfile(project / WORKFLOW)`, a module constant `WORKFLOW = ".github/workflows/agent-process.yml"` (as `init.WORKFLOW`, which the gate cannot import before it), instead of `_has_block`, keep `_has_block` for `release_drift`, and update the module docstring's gate sentence and the "after the block gate" comments in `_prune` and `export_identity` to "after the workflow gate"; verify `python -m pytest tests/publisher/test_session_start.py -q` is green
- [x] 2.2 Amend ADR 0050 D3's first sentence to name the workflow gate shared with the `PreToolUse` and `SessionEnd` hooks, and add `::test_session_start_skips_identity_in_an_unadopted_project` to its Confirmation beside the other session-start tests of D3; reword `skills/agent-process/SKILL.md` Install's "In a repository with the block it mints" to the repository carrying that workflow; verify `grep -n "agent-process.yml\|unadopted_project" .agent-process/docs/adr/0050-the-agent-acts-as-a-github-app.md` shows both and `grep -n "with the block it mints" skills/agent-process/SKILL.md` shows nothing; commit 2.1–2.2 with their ticks

## 3. Verify

- [x] 3.1 Run `/simplify` without an argument and commit its edits
- [x] 3.2 Run `openspec validate --strict --all`
- [x] 3.3 Run the `test` that `.github/agent-process-quality.json` declares

## 4. Deliver

- [x] 4.1 Run `agent-process archive_change session-identity-gates-on-the-workflow`, then `gh pr create --title "fix: session-identity-gates-on-the-workflow" --body-file <report>`. The report names the tracking issue as a plain reference and carries the scenario-to-test map, the reproduction and the local cleanup in the proposal's Impact. It names the principles the change interacts with: §I, §IV, §V and §VII
- [ ] 4.2 Run `gh pr merge <PR> --auto --squash`, then `agent-process wait_for_pr <PR>`, and handle review threads per the delivery procedure

## Scenario → test map

| Scenario | Test |
| --- | --- |
| distribution / Token taken | `tests/publisher/test_session_start.py::test_session_start_takes_the_agent_token` (unchanged: `export_identity` is below the gate) |
| distribution / Identity missing | `tests/publisher/test_session_start.py::test_session_start_reports_the_marker`, `::test_session_start_reports_a_missing_identity` |
| distribution / Project without the block | `tests/publisher/test_session_start.py::test_session_start_skips_identity_outside_the_block` (unchanged: it already has no workflow) |
| distribution / Unadopted project | `tests/publisher/test_session_start.py::test_session_start_skips_identity_in_an_unadopted_project` |
