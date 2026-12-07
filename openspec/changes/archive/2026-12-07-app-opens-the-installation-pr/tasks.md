## 0. Delivery start

- [x] 0.1 Run `agent-process start_change app-opens-the-installation-pr --planner Claude --implementer Claude` (tracking issue 540), enter the worktree it prints with `EnterWorktree`, and run every later task there; verify the branch is linked to the issue and the plan commit exists

## 1. RED

- [x] 1.1 In `tests/publisher/init_harness.py` let `FakeGitHub` answer `gh auth login --with-token` by recording the token under the call's `GH_CONFIG_DIR`; reuse `FakeGitHub.calls`, `FakeGitHub.rulesets` and `IDENTITY_VARS` for the assertions
- [x] 1.2 In `tests/publisher/test_init_remote.py` add `test_app_opens_the_pr_from_another_session` (the App's installation readable via `agent_app`, no `GH_CONFIG_DIR` in the run's environment, `GH_TOKEN` set to a sentinel; issue and PR creation run without `GH_TOKEN` and `GITHUB_TOKEN`, with a `GH_CONFIG_DIR` holding the minted token; the onboarding reads (`gh_json`) run without the three identity variables; the directory is gone after the run; no output line carries the sentinel or the minted token) and `test_onboarding_without_the_app_is_a_conflict` (parametrized dry-run and confirm; the App not installed: `conflict onboarding-pr` naming the reason and Install's Prepare, exit 2, no mint, no write)
- [x] 1.3 Run `agent-process check_red` on the tests of 1.2, verify each fails for the missing behaviour, and commit RED with the group 1 ticks

## 2. Identity of the onboarding calls

- [x] 2.1 Extract the `Commands` adapter from `manual.installation`
- [x] 2.2 In `init.py` drop `_gh_json`'s `session`, read the installation once in `_run`, and bind `onboarding.Target.gh` to the App's writer (lazy `app_token.login` into a `TemporaryDirectory` held by an `ExitStack` without `ignore_cleanup_errors`, a failed mint an `InstallError`) (design D1, D2); verify `python -m pytest tests/publisher/test_init_remote.py -q`
- [x] 2.3 Add `onboarding.Target.no_app`, set by `_run` to the installation's reason followed by the Prepare remedy, and make `_pr_step` return `conflict` with it whatever the PR's state (design D3); the test sandbox installs the App by default; verify `python -m pytest tests/publisher/test_init_remote.py tests/publisher/test_init_conflicts.py tests/publisher/test_init_post_merge.py -q`, then commit group 2 with its ticks

## 3. Docs

- [x] 3.1 Amend ADR 0050 D6 per design.md and update `init.py`'s docstring line on which `gh` calls run as the person; SKILL.md stays unchanged, since the conflict names its remedy. Commit group 3 with its ticks

## 4. Verify

- [x] 4.1 Run `/simplify` without an argument and commit its edits
- [x] 4.2 Run `openspec validate --strict --all`
- [x] 4.3 Run the `test` that `.github/agent-process-quality.json` declares

## 5. Deliver

- [x] 5.1 Run `agent-process archive_change app-opens-the-installation-pr`, then `gh pr create --title "fix: app-opens-the-installation-pr" --body-file <report>`. The report names the tracking issue as a plain reference and carries the scenario-to-test map. It names the principles the change interacts with: goal 1 and goal 3, §III/§IV (no silent identity fallback), and §VII (reuse of `app_token.login` and `manual`)
- [ ] 5.2 Run `gh pr merge <PR> --auto --squash`, then `agent-process wait_for_pr <PR>`, and handle review threads per the delivery procedure

## Scenario → test map

| Scenario | Test |
| --- | --- |
| distribution / Upgrade from another session | `tests/publisher/test_init_remote.py::test_app_opens_the_pr_from_another_session` |
| distribution / Onboarding without the App | `tests/publisher/test_init_remote.py::test_onboarding_without_the_app_is_a_conflict` |
