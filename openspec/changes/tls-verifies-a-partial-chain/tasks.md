## 0. Delivery start

- [x] 0.1 Run `agent-process start_change tls-verifies-a-partial-chain --planner Claude --implementer Claude` (tracking issue 539), enter the worktree it prints with `EnterWorktree`, and run every later task there; verify the branch is linked to the issue and the plan commit exists

## 1. RED

- [x] 1.1 Add `tests/publisher/test_tls.py::test_request_verifies_a_partial_chain`, parametrized over `app_token._Http().call` and `readings_setup.Client(...)._call`: replace `urllib.request.urlopen` with a fake that records its `context` keyword and answers `{}`; assert the context is an `ssl.SSLContext` with `verify_mode == ssl.CERT_REQUIRED`, `check_hostname`, and `VERIFY_X509_PARTIAL_CHAIN` in `verify_flags`
- [x] 1.2 Run `agent-process check_red` on the test of 1.1, verify both cases fail for the missing context, and commit RED with the group 1 ticks

## 2. Implementation

- [x] 2.1 Add `skills/agent-process/scripts/tls.py` per design D1, and add `tls.py` to the list of the skill's scripts in `tests/publisher/test_plugin.py` and `tests/publisher/test_start_change.py`; verify `python -m pytest tests/publisher/test_plugin.py tests/publisher/test_start_change.py -q` is green
- [x] 2.2 In `app_token._Http.call` and `readings_setup.Client._call` replace `urllib.request.urlopen(request, timeout=60)` with `tls.urlopen(request)`; verify `python -m pytest tests/publisher/test_tls.py tests/publisher/test_app_token.py -q` is green and, on this Windows machine with Python 3.12, `tls.urlopen` of `https://api.github.com/zen` answers under `PYTHONHASHSEED` 0, 2 and 3 (the seeds of the reproduction); commit 2.1–2.2 with their ticks

## 3. Verify

- [ ] 3.1 Run `/simplify` without an argument and commit its edits
- [ ] 3.2 Run `openspec validate --strict --all`
- [ ] 3.3 Run the `test` that `.github/agent-process-quality.json` declares

## 4. Deliver

- [ ] 4.1 Run `agent-process archive_change tls-verifies-a-partial-chain`, then `gh pr create --title "fix: tls-verifies-a-partial-chain" --body-file <report>`. The report names the tracking issue as a plain reference and carries the scenario-to-test map and the reproduction. It names the principles the change interacts with: §I, §V and §VII
- [ ] 4.2 Run `gh pr merge <PR> --auto --squash`, then `agent-process wait_for_pr <PR>`, and handle review threads per the delivery procedure

## Scenario → test map

| Scenario | Test |
| --- | --- |
| distribution / GitHub API request | `tests/publisher/test_tls.py::test_request_verifies_a_partial_chain[app_token]` |
| distribution / Grafana API request | `tests/publisher/test_tls.py::test_request_verifies_a_partial_chain[readings_setup]` |
