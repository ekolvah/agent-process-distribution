## Context

`ci_check.check_pytest` runs two serial pytest passes. The first is the process suite
(`-c .agent-process/pyproject.toml tests/agent_process`). The second is the product suite
(the root `pyproject.toml`, `testpaths = ["tests/publisher"]`). Both the pre-push hook and
the CI `pytest` job run this function. The measurements and the root cause are in
proposal.md, Why.

## Standard approach

`pytest-xdist` (`-n auto`: one worker per CPU, default `--dist load`;
https://pytest-xdist.readthedocs.io/en/stable/distribution.html). Both passes ran green under
it (proposal.md, Why), so the suite does not depend on serial order.

**Non-Goal:** making individual tests faster (fewer real `git push` or venv builds); that
trades away what they prove, and xdist already meets the goal.

## Decisions

1. **`ci_check` passes `-n auto` on both pytest commands.** It does not go into `addopts` in
   `pyproject.toml`. The cost of the 15-minute hook is paid in the gate only. With `addopts`,
   every `python -m pytest <one test>` during development would start 16 workers first.
   Rejected alternatives:
   - Splitting the suite across processes inside `ci_check`. That rebuilds xdist as a bespoke
     script (§VII, scripts over instructions).
   - An antivirus exclusion. That is per-machine configuration the repository cannot carry,
     and no observation names scanning as the cause.
2. **`pytest-xdist==3.8.0` is added by hand to `requirements-dev.in` and
   `requirements-dev.txt`,** as the file is actually kept: despite its `pip-compile` header it
   pins only top-level packages, and a real `pip-compile` would rewrite it. `check_requirements`
   keeps the two files consistent, and `pip-audit` covers the pin like every other.
3. **No ADR.** This is a dev-only scheduling choice in one repository-local script. Nothing
   ships to consumers, and the decision and its alternatives are recorded here.

## Risks / Trade-offs

- **A checkout whose environment predates the change fails at `-n`.** Pytest exits non-zero
  with `unrecognized arguments: -n auto`. That fails loudly (§IV); see Migration Plan.
- **Timing-sensitive tests under CPU contention.** `test_session_start.py`'s lock tests, such
  as `test_install_reports_a_lock_held_too_long` and
  `test_parallel_install_waits_and_reuses_the_environment`, run beside 15 other workers.
  They passed in the trial run, which is why `-n auto` is not capped. If one turns flaky, it surfaces as a failed pre-push or a
  failed CI `pytest` job on that head; it does not pass silently. Its cause is then fixed per
  §V, not retried.
- **Module-scoped fixtures run once per worker,** for example `conftest.process_repo`. That
  repeats their setup cost but not their behaviour. It is already part of the measured
  169 s.
- **The CI runner has fewer CPUs** (ubuntu-latest), so CI gains less. It still runs the same
  tests.

## Migration Plan

After merge, each local checkout re-runs the declared `setup`
(`python -m pip install -r .agent-process/requirements.txt -r .agent-process/requirements-dev.txt`).
CI already runs it on every job. Rollback: revert the two `-n auto` arguments and the pin.
