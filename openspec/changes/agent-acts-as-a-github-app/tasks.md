## 0. Delivery start

- [x] 0.1 After PR #535 merges, run `agent-process start_change agent-acts-as-a-github-app --planner Claude --implementer Claude` (tracking issue 532), enter the worktree it prints with `EnterWorktree`, and run every later task there; verify the branch is linked to the issue and the plan commit exists

## 1. RED

- [x] 1.1 Add `tests/publisher/test_app_token.py` with an in-memory double of the `openssl` and HTTP Protocols and sentinel key and token strings: `test_jwt_claims` (RS256 header, `iat` 60 s back, `exp` ≤ 10 min, `iss` the App ID), `test_installation_reasons` (app-id unset, key missing, JWT refused, installation 404, each missing write permission of `APP_PERMISSIONS` including `actions`, `administration: write`, each a reason), `test_login_clears_identity_vars` (the `gh auth login` call runs without `GH_TOKEN` and `GITHUB_TOKEN` though the caller's environment holds them, with the session `GH_CONFIG_DIR`), `test_credentials_stay_out_of_output` (login and refresh, succeeding and failing, print no sentinel), `test_refresh_mints_near_expiry` and `test_refresh_skips_a_fresh_token` (parametrized at the 35-minute boundary), `test_refresh_failure_does_not_block`, `test_parallel_refresh_mints_once`, `test_refresh_skips_a_session_without_directory`, `test_login_writes_the_named_directory`, `test_session_end_removes_its_directory`
- [x] 1.2 In `tests/publisher/test_session_start.py` rewrite `test_session_start_takes_the_agent_token` (a sentinel token, absent from the output), `test_session_start_reports_a_missing_identity`, `test_session_start_reports_the_marker` and `test_session_start_skips_identity_outside_the_block` to the App (env file exports `GH_CONFIG_DIR` and unsets `GH_TOKEN GITHUB_TOKEN`); add `test_session_start_prunes_only_week_old_session_dirs` (a directory whose `refresh-after` passed an hour ago stays)
- [x] 1.3 In `tests/publisher/test_init_post_merge.py`, with `init_harness.py` and `init_reads.py` serving the App double: drop `agent-collaborator` and `agent-project` from `POST_MERGE`; `test_post_merge_steps_are_written` asserts `AGENT_BOT` = the slug, that every post-merge, Project, secret and variable `gh` call except the `agent-board` read runs without `GH_TOKEN`, `GITHUB_TOKEN`, `GH_CONFIG_DIR`, and that this read carries the board token as `GH_TOKEN` alone; rewrite `test_agent_identity_pending_is_manual` (parametrized by the reasons of 1.1) and `test_agent_identity_holds`; add `test_agent_board_pending_is_manual` (file missing, `viewerCanUpdate` false, `field-list` refused for missing `read:org`/`read:discussion`, repository unreadable) , `test_agent_board_before_a_project` and `test_agent_board_holds`, all with sentinel key and tokens absent from the output; delete `test_agent_account` and `test_agent_account_ambiguous`
- [x] 1.4 In `tests/publisher/test_activate_protection.py::test_a_clone_with_the_agent_identity` set `GH_CONFIG_DIR` too and assert no call carries it; in `tests/publisher/test_init_review_secret.py::test_secret_set_from_token_file` and `tests/publisher/test_init_readings.py::test_setup_performed` set `GH_TOKEN` and `GH_CONFIG_DIR` and assert the secret, variable and name-list calls run without `GH_TOKEN`, `GITHUB_TOKEN` and `GH_CONFIG_DIR`
- [x] 1.5 Add `tests/publisher/test_set_status.py::test_board_calls_carry_the_board_token` and `::test_missing_board_token_writes_nothing`; add to `tests/publisher/test_board_token.py` `test_start_change_board_calls_carry_the_board_token` and `test_finish_propose_board_calls_carry_the_board_token` (separate `gh` and `board` doubles: every Project call reaches `board`; `gh issue develop`, `gh issue create` and the comment reach `gh`) and `test_missing_board_token_creates_no_issue_or_branch` (`finish_propose` and `start_change`)
- [x] 1.6 Add `tests/publisher/test_plugin.py::test_plugin_hooks_refresh_the_token_in_an_adopted_repository` (a guarded `PreToolUse` `Bash` entry running `app_token pre-bash` with no shell pre-check, and a guarded `SessionEnd` entry running `app_token end`; the `SessionStart` entry has no matcher, so it runs after `/clear`); in `tests/publisher/test_planning_workflow.py` update `test_install_continues_past_the_installation_pr` to the row fixes and delete `test_install_identity_step_asks_nothing`
- [x] 1.7 Run `agent-process check_red` on the tests of 1.1–1.6, verify each fails for the missing behaviour, and commit RED with the group 1 ticks

## 2. Token

- [x] 2.1 Add `skills/agent-process/scripts/app_token.py` per design D2–D4: `installation(project)` returning the id, `app_slug` and permissions or a reason; `APP_PERMISSIONS`; `login --dir` minting into the named directory with `identity_env()` plus that `GH_CONFIG_DIR`, printing the directory, re-minting when due; `pre-bash` refreshing under the session directory's own lock; `end` removing the session's directory; verify `python -m pytest tests/publisher/test_app_token.py -q`
- [x] 2.2 In `skills/agent-process/scripts/plugin_env.py` replace `export_identity`'s `GH_TOKEN` with the session directory export, unsetting `IDENTITY_VARS` (design D4, D6), and prune directories whose `refresh-after` passed more than seven days ago; add to `hooks/hooks.json` the guarded `PreToolUse` `Bash` entry running `sh bin/agent-process app_token pre-bash` and the guarded `SessionEnd` entry running `app_token end`; verify `python -m pytest tests/publisher/test_session_start.py tests/publisher/test_plugin.py -q`, then commit 2.1–2.2 with their ticks

## 3. Board and init

- [x] 3.1 In `skills/agent-process/scripts/set_status.py` add `IDENTITY_VARS`, `identity_env` (with `person_env` as `identity_env()`) and `board_gh`, and give `set_status`, `area_options`, `check_area` and `status` (moved from `start_change.py`'s `_status`) a `board` runner defaulting to it; add `manual.BOARD_TOKEN_FILE` and `board_token()` over `_token_file`; give `start_change.py` and `finish_propose.py` a `board` runner beside `gh`, passed to those calls, and call `board_token()` first (design D5, D6); verify `python -m pytest tests/publisher/test_set_status.py tests/publisher/test_start_change.py tests/publisher/test_board_token.py -q`
- [x] 3.2 In `manual.py` replace `agent_token` and `BOT_KEY` with `app_token.installation` and add the `agent-board` row reading `post_merge.PROJECT_READ` and `set_status`'s `field-list` with `board_gh`; in `post_merge.py` drop `agent-collaborator`, `agent-project`, `_agent_login` and `_Run.agent_env`, and give `agent-variable` the installation's `app_slug`; in `init.py` drop `--agent` and run the Project calls (and `project_areas.py`), `manual._names` and the secret and variable steps of `readings_setup.py` with `person_env()` (design D6, D7); verify `python -m pytest tests/publisher/test_init_post_merge.py tests/publisher/test_init_remote.py tests/publisher/test_activate_protection.py tests/publisher/test_init_review_secret.py tests/publisher/test_init_readings.py -q`, then commit 3.1–3.2 with their ticks

## 4. Docs

- [x] 4.1 Write `.agent-process/docs/adr/0050-the-agent-acts-as-a-github-app.md` (design D1, carrying D2 and D4–D7 of ADR 0040, its Confirmation naming the tests of the map) and set ADR 0040's status to `superseded by ADR-0050`
- [x] 4.2 In `skills/agent-process/SKILL.md` rewrite Prepare per design D8, steps 2, 4 and 5 without `--agent` and `agent-process.bot`, and the plugin paragraph per D4; in `README.md` replace the bot account with the App; verify `python -m pytest tests/publisher/test_planning_workflow.py -q`, then commit group 4 with its ticks

## 5. Verify

- [x] 5.1 Run `/simplify` without an argument and commit its edits
- [x] 5.2 Run `openspec validate --strict --all`
- [x] 5.3 Run the `test` that `.github/agent-process-quality.json` declares

## 6. Live identity

- [ ] 6.1 Ask the person to do design D8 for this repository: the App created and installed with those permissions, its key at `~/.claude/agent-process-app.pem`, `git config --global agent-process.app-id <id>`, a classic PAT with `project`, `read:org` and `read:discussion` at `~/.claude/agent-process-board-token`. The agent enters no key or token
- [ ] 6.2 Show the person the `app_slug` that `app_token.installation` reads and, on their confirmation, run `gh variable set AGENT_BOT --body <slug>` with `person_env()` (design D9); verify `gh variable list` shows it

## 7. Deliver

- [ ] 7.1 Run `agent-process archive_change agent-acts-as-a-github-app`; push and run `gh pr create --title "feat: agent-acts-as-a-github-app" --body-file <report>` as the App per design D9. The report names issue 532 as a plain reference, carries the scenario-to-test map and the migration of design, and names goal 1, goal 3, §II, §IV and §VII
- [ ] 7.2 Run `gh pr merge <PR> --auto --squash` and `agent-process wait_for_pr <PR>` as the App per design D9, and handle review threads per the delivery procedure; confirm the PR's author is `<slug>[bot]` and its `agent-review` passed

## Scenario → test map

| Scenario | Test |
| --- | --- |
| distribution / A clone with the agent's identity | `tests/publisher/test_activate_protection.py::test_a_clone_with_the_agent_identity`, `tests/publisher/test_init_post_merge.py::test_post_merge_steps_are_written`, `tests/publisher/test_init_review_secret.py::test_secret_set_from_token_file`, `tests/publisher/test_init_readings.py::test_setup_performed` |
| distribution / Identity pending | `tests/publisher/test_init_post_merge.py::test_agent_identity_pending_is_manual` |
| distribution / Identity holds | `tests/publisher/test_init_post_merge.py::test_agent_identity_holds` |
| distribution / Token taken | `tests/publisher/test_session_start.py::test_session_start_takes_the_agent_token`, `tests/publisher/test_app_token.py::test_login_clears_identity_vars` |
| distribution / Identity missing | `tests/publisher/test_session_start.py::test_session_start_reports_a_missing_identity` |
| distribution / Project without the block | `tests/publisher/test_session_start.py::test_session_start_skips_identity_outside_the_block` |
| distribution / Before the merge | `tests/publisher/test_init_post_merge.py::test_post_merge_waits_for_the_merge` |
| distribution / Upgrade with the steps done | `tests/publisher/test_init_post_merge.py::test_post_merge_upgrade_done_is_unchanged` |
| distribution / After the merge | `tests/publisher/test_init_post_merge.py::test_post_merge_steps_are_written` |
| distribution / Quality not observed | `tests/publisher/test_init_post_merge.py::test_post_merge_protection_not_observed` (unchanged) |
| distribution / Installation PR merged | `tests/publisher/test_planning_workflow.py::test_install_continues_past_the_installation_pr` |
| distribution / Unasked upgrade PR merged | `tests/publisher/test_planning_workflow.py::test_upgrade_approval_is_its_consent` (unchanged) |
| distribution / Token near expiry | `tests/publisher/test_app_token.py::test_refresh_mints_near_expiry` |
| distribution / Token fresh | `tests/publisher/test_app_token.py::test_refresh_skips_a_fresh_token` |
| distribution / Refresh fails | `tests/publisher/test_app_token.py::test_refresh_failure_does_not_block` |
| distribution / Board token missing | `tests/publisher/test_init_post_merge.py::test_agent_board_pending_is_manual` |
| distribution / Board token before a Project | `tests/publisher/test_init_post_merge.py::test_agent_board_before_a_project` |
| distribution / Session ends | `tests/publisher/test_app_token.py::test_session_end_removes_its_directory`, `tests/publisher/test_session_start.py::test_session_start_prunes_only_week_old_session_dirs` |
| distribution / Board token holds | `tests/publisher/test_init_post_merge.py::test_agent_board_holds` |
| distribution / Credentials in play | `tests/publisher/test_app_token.py::test_credentials_stay_out_of_output` (login, refresh), `tests/publisher/test_session_start.py::test_session_start_takes_the_agent_token`, `tests/publisher/test_init_post_merge.py::test_agent_board_holds` (`init`) |
| state / Board token present | `tests/publisher/test_set_status.py::test_board_calls_carry_the_board_token`, `tests/publisher/test_board_token.py::test_start_change_board_calls_carry_the_board_token`, `tests/publisher/test_board_token.py::test_finish_propose_board_calls_carry_the_board_token` |
| state / Board token missing | `tests/publisher/test_set_status.py::test_missing_board_token_writes_nothing`, `tests/publisher/test_board_token.py::test_missing_board_token_creates_no_issue_or_branch` |
