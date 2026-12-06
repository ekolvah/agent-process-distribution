## 0. Delivery start

- [x] 0.1 Run `agent-process start_change review-admits-the-agent-account --planner Claude --implementer Claude` (tracking issue 533), enter the worktree it prints with `EnterWorktree`, and run every later task there; verify the branch is linked to the issue and the plan commit exists

## 1. Bootstrap (the person's step)

- [ ] 1.1 Ask the person to run `gh variable set AGENT_BOT --body ekolvah-agent --repo ekolvah/agent-process-distribution` (design D3); verify `gh variable list --repo ekolvah/agent-process-distribution --json name,value` lists it

## 2. RED

- [x] 2.1 In `tests/publisher/test_reusable_workflows.py` extend `test_agent_review_reviews_every_head_and_enforces_threads`: the `Claude review` step's `with.allowed_bots` equals `${{ vars.AGENT_BOT }}`, and no workflow under `.github/workflows/` passes `allowed_bots: '*'`
- [x] 2.2 In `tests/publisher/test_init_post_merge.py` insert `agent-variable` after `agent-project` in `POST_MERGE`. Make `_done_states` set `sandbox.github.variables["AGENT_BOT"] = AGENT`. In `tests/publisher/init_reads.py` `_gh_kind`, map `("variable", "set")` to `"variable"` and add `variable` to its docstring's list of write kinds. In `test_post_merge_steps_are_written` add `"variable"` to the expected `_non_reads` and assert `github.variables["AGENT_BOT"] == AGENT`. Add `["variable", "set"]` to `commands` in `_post_merge_call`, so the person-env assertion covers the new write. `test_post_merge_waits_for_the_merge` and `test_post_merge_upgrade_done_is_unchanged` then cover the new label through `POST_MERGE`
- [x] 2.3 Run `agent-process check_red` on the tests of 2.1–2.2, verify each fails for the missing `allowed_bots` and the missing `agent-variable` step, and commit RED with the group 2 ticks

## 3. Implementation

- [ ] 3.1 In `.github/workflows/reusable-agent-review.yml` add `allowed_bots: ${{ vars.AGENT_BOT }}` to the `Claude review` step's `with` (design D1); verify `python -m pytest tests/publisher/test_reusable_workflows.py -q` is green
- [ ] 3.2 In `skills/agent-process/scripts/post_merge.py` add `_variable(run)` per design D2 and list it as `("agent-variable", _variable)` after `("agent-project", _project)`; update the module docstring's list; verify `python -m pytest tests/publisher/test_init_post_merge.py tests/publisher/test_init_remote.py -q` is green, then commit 3.1–3.2 with their ticks
- [ ] 3.3 In `skills/agent-process/SKILL.md` Install step 5, add `AGENT_BOT` to the list of `after-merge` steps it writes. In `.agent-process/docs/adr/0040-the-agent-runs-under-its-own-identity.md` Consequences, add that a hidden agent account passes `agent-review` only through `AGENT_BOT`, and that the GitHub App of #532 is the fix for the account itself. Verify `python -m pytest tests/publisher/test_planning_workflow.py -q` is green, then commit 3.3 with its tick

## 4. Verify

- [ ] 4.1 Run `/simplify` without an argument and commit its edits
- [ ] 4.2 Run `openspec validate --strict --all`
- [ ] 4.3 Run the `test` that `.github/agent-process-quality.json` declares

## 5. Deliver

- [ ] 5.1 Run `agent-process archive_change review-admits-the-agent-account`, then `gh pr create --title "fix: review-admits-the-agent-account" --body-file <report>`. The report names the tracking issue as a plain reference and carries the scenario-to-test map and design D3's bootstrap. It also names the principles the change interacts with: goal 1, goal 3 and §VII. Then ask the person to push one empty commit to the PR head (design D3), for example `git commit --allow-empty -m "chore: run agent-review as the person"` followed by `git push`. This step must not run from the agent's identity
- [ ] 5.2 Run `gh pr merge <PR> --auto --squash`, then `agent-process wait_for_pr <PR>`, and handle review threads per the delivery procedure. A "non-human actor" refusal of `agent-review` on an agent head is expected: after every agent push (a review fix included) ask the person for another empty commit on top (design D3)
- [ ] 5.3 Read the PR's `agent-review` run log on the person's last push and confirm it passed. Once the PR merges, confirm that the next bot PR's `agent-review` logs `Actor ekolvah-agent is in allowed_bots list`

## Scenario → test map

| Scenario | Test |
| --- | --- |
| distribution / Before the merge | `tests/publisher/test_init_post_merge.py::test_post_merge_waits_for_the_merge` |
| distribution / Upgrade with the steps done | `tests/publisher/test_init_post_merge.py::test_post_merge_upgrade_done_is_unchanged` |
| distribution / After the merge | `tests/publisher/test_init_post_merge.py::test_post_merge_steps_are_written` |
| distribution / Quality not observed | `tests/publisher/test_init_post_merge.py::test_post_merge_protection_not_observed` (unchanged) |
| review-and-merge / Agent account's PR | `tests/publisher/test_reusable_workflows.py::test_agent_review_reviews_every_head_and_enforces_threads` |
