## 0. Delivery start

- [x] 0.1 Run `agent-process start_change app-opens-the-installation-pr --planner Claude --implementer Claude` (tracking issue 540), enter the worktree it prints with `EnterWorktree`, and run every later task there; verify the branch is linked to the issue and the plan commit exists

## 1. RED

- [ ] 1.1 In `tests/publisher/init_harness.py` let `FakeGitHub` answer `gh auth login --with-token` by recording the token under the call's `GH_CONFIG_DIR`; reuse `FakeGitHub.calls`, `FakeGitHub.rulesets` and `IDENTITY_VARS` for the assertions
- [ ] 1.2 In `tests/publisher/test_init_remote.py` add `test_app_opens_the_pr_from_another_session` (the App's installation readable via `agent_app`, no `GH_CONFIG_DIR` in the run's environment, `GH_TOKEN` set to a sentinel; issue and PR creation run without `GH_TOKEN` and `GITHUB_TOKEN`, with a `GH_CONFIG_DIR` holding the minted token; the onboarding reads (`gh_json`) run without the three identity variables; the directory is gone after the run; no output line carries the sentinel or the minted token), `test_first_install_opens_the_pr_as_the_person` (no App, no approval ruleset; issue and PR creation run without the three identity variables; no mint), and `test_approval_ruleset_without_the_app_is_a_conflict` (parametrized dry-run and confirm, and over the approval ruleset in `FakeGitHub.rulesets` or an unreadable rulesets list; the App not installed: `conflict onboarding-pr` naming the reason and Install's Prepare, exit 2, no write)
- [ ] 1.3 Run `agent-process check_red` on the tests of 1.2, verify each fails for the missing behaviour, and commit RED with the group 1 ticks

## 2. Identity of the onboarding calls

- [ ] 2.1 Extract `activate_protection.named(gh, repo, name)` from `plan` and the `Commands` adapter from `manual.installation`; verify `python -m pytest tests/publisher/test_activate_protection.py -q`
- [ ] 2.2 In `init.py` drop `_gh_json`'s `session`, read the installation once in `_run`, and bind `onboarding.Target.gh` to the App's writer (lazy `app_token.login` into a `TemporaryDirectory` held by an `ExitStack` without `ignore_cleanup_errors`, a failed mint an `InstallError`) or to `person_env()` (design D1, D2); verify `python -m pytest tests/publisher/test_init_remote.py -q`
- [ ] 2.3 Add `onboarding.Target.unapprovable`, set by `_run` from `named` when the installation does not read (a `Refusal` or unreadable list is a reason too, followed by the Prepare remedy), and make `_pr_step` return `conflict` with it where it would plan (design D3); verify `python -m pytest tests/publisher/test_init_remote.py tests/publisher/test_init_conflicts.py tests/publisher/test_init_post_merge.py -q`, then commit group 2 with its ticks

## 3. Docs

- [ ] 3.1 Amend ADR 0050 D6 per design.md and update `init.py`'s docstring line on which `gh` calls run as the person; SKILL.md stays unchanged, since the conflict names its remedy. Commit group 3 with its ticks

## 4. Verify

- [ ] 4.1 Run `/simplify` without an argument and commit its edits
- [ ] 4.2 Run `openspec validate --strict --all`
- [ ] 4.3 Run the `test` that `.github/agent-process-quality.json` declares

## 5. Deliver

- [ ] 5.1 Run `agent-process archive_change app-opens-the-installation-pr`, then `gh pr create --title "fix: app-opens-the-installation-pr" --body-file <report>`. The report names the tracking issue as a plain reference and carries the scenario-to-test map. It names the principles the change interacts with: goal 1 and goal 3, §III/§IV (no silent identity fallback), and §VII (reuse of `app_token.login`, `activate_protection` and `manual`)
- [ ] 5.2 Run `gh pr merge <PR> --auto --squash`, then `agent-process wait_for_pr <PR>`, and handle review threads per the delivery procedure

## Scenario → test map

| Scenario | Test |
| --- | --- |
| distribution / Upgrade from another session | `tests/publisher/test_init_remote.py::test_app_opens_the_pr_from_another_session` |
| distribution / First install without the App | `tests/publisher/test_init_remote.py::test_first_install_opens_the_pr_as_the_person` |
| distribution / Approval ruleset without the App | `tests/publisher/test_init_remote.py::test_approval_ruleset_without_the_app_is_a_conflict` |
