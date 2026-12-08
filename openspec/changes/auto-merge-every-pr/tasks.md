## 0. Delivery start

- [x] 0.1 Run `agent-process start_change auto-merge-every-pr --planner Claude --implementer Claude` (tracking issue 546), enter the worktree it prints with `EnterWorktree`, and run every later task there; verify the branch is linked to the issue and the plan commit exists

## 1. RED

- [x] 1.1 Add `tests/publisher/test_auto_merge_workflow.py`: `test_auto_merge_workflow_render` parses `.github/workflows/auto-merge.yml` and the text `init._caller_text(AUTO_MERGE)` renders and asserts the *Auto-merge workflow render* scenario; `test_app_key_missing` takes the guard step's `run` script from the parsed file, runs it with empty `AGENT_APP_CLIENT_ID`/`AGENT_APP_KEY` and a `PATH` whose `gh` fails, and asserts the *App key missing* scenario (exit 0, `::warning::` naming both, no `gh` call, the mint and merge steps conditioned on the guard's output)
- [x] 1.2 In `tests/publisher/test_init_post_merge.py` add `test_merge_app_set` (installation readable, variable, environment and secret absent → `gh variable set AGENT_APP_CLIENT_ID` with the `client_id` the fake `GET /app` returns, the environment `auto-merge` written with the default branch as its only deployment branch, and `gh secret set AGENT_APP_KEY --env auto-merge` with the key file's bytes on standard input, the key absent from captured output and from every argv) and `test_merge_app_unchanged` (variable reads the client id, environment allows only the default branch, secret name present → `unchanged`, no write); extend `test_post_merge_steps_are_written` and `test_post_merge_waits_for_the_merge` to five transitions; add `.github/workflows/auto-merge.yml` to the footprint list of `init_harness.py` and the template list of `test_plugin.py`
- [x] 1.3 Run `agent-process check_red` on the node ids of 1.1–1.2, verify each fails for the missing workflow or transition, and commit RED with the group 1 ticks

## 2. Workflow

- [ ] 2.1 Add `skills/agent-process/templates/auto-merge.yml` per the spec: managed header and `$${{ }}` escapes as `task-readings.yml`; `environment: auto-merge`; a guard step exporting whether `vars.AGENT_APP_CLIENT_ID` and `secrets.AGENT_APP_KEY` are set, with `echo "::warning::..."` when not; `actions/create-github-app-token@v3` (`client-id`, `private-key`) and the merge step, shaped as the auto-merge step of `.github/workflows/release-please.yml` (`GH_TOKEN`, `GH_REPO`, `gh pr merge --auto --squash "$PR"`), both conditioned on the guard; render it to `.github/workflows/auto-merge.yml`, add it to `TEMPLATES` and as `_file_step(ctx, "auto-merge", AUTO_MERGE, _caller_text(AUTO_MERGE))` after `task-readings` in `init.py`, with the docstring step list renumbered; verify `pytest tests/publisher/test_auto_merge_workflow.py tests/publisher/test_init.py tests/publisher/test_plugin.py -q` is green

## 3. Post-merge transition

- [ ] 3.1 In `post_merge.py` add `("merge-app", _merge_app)` after `auto-merge` among the App transitions: the client id from `GET /app` under `app_token.jwt`, the key from `app_token.KEY_FILE`; write the variable as `_variable` does, the environment with `gh api -X PUT repos/<repo>/environments/auto-merge` (custom deployment branch policy) and its default-branch policy, and the secret through `readings_setup.gh_step(..., "secret", "set", "AGENT_APP_KEY", "--env", "auto-merge", "--repo", repo, input=key)`; `unchanged` when all three read as planned; verify `pytest tests/publisher/test_init_post_merge.py tests/publisher/test_init.py -q` is green
- [ ] 3.2 Update `skills/agent-process/SKILL.md` Install where it lists the post-merge transitions, and write `.agent-process/docs/adr/0051-every-pr-auto-merges-as-the-app.md` (design D2, D3 with the `GITHUB_TOKEN` alternative and its rejected reason, D3a, D5, the stale-key report and fix from Risks); commit groups 2–3 with their ticks

## 4. Verify

- [ ] 4.1 Run `/simplify` without an argument and commit its edits
- [ ] 4.2 Run `openspec validate --strict --all`
- [ ] 4.3 Run the `test` that `.github/agent-process-quality.json` declares

## 5. Deliver

- [ ] 5.1 Run `agent-process archive_change auto-merge-every-pr`, then `gh pr create --title "feat: auto-merge-every-pr" --body-file <report>`. The report names the tracking issue as a plain reference, carries the scenario-to-test map, states design **Risks**, names the principles it interacts with (§III, §IV, goal 3) and names the person's one-time commands for this repository from design Migration Plan, with the App's client id filled in
- [ ] 5.2 Run `gh pr merge <PR> --auto --squash`, then `agent-process wait_for_pr <PR>` and handle review threads per the delivery procedure

## Scenario → test map

| Scenario | Test |
| --- | --- |
| distribution / Auto-merge workflow render | `tests/publisher/test_auto_merge_workflow.py::test_auto_merge_workflow_render`; live: design Risks |
| distribution / App key missing | `tests/publisher/test_auto_merge_workflow.py::test_app_key_missing` |
| distribution / Fresh repository, Installation of another release | `tests/publisher/test_init.py` footprint tests via `init_harness.py`, `tests/publisher/test_plugin.py` template list |
| distribution / Before the merge | `tests/publisher/test_init_post_merge.py::test_post_merge_waits_for_the_merge` |
| distribution / Upgrade with the steps done | `tests/publisher/test_init_post_merge.py::test_post_merge_upgrade_done_is_unchanged`, `::test_merge_app_unchanged` |
| distribution / After the merge | `tests/publisher/test_init_post_merge.py::test_post_merge_steps_are_written`, `::test_merge_app_set` |
| distribution / Quality not observed | `tests/publisher/test_init_post_merge.py::test_post_merge_protection_not_observed` |
