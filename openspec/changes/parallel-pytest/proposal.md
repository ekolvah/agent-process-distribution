## Why

The pre-push hook runs `ci_check`, and on Windows it takes about 15 minutes. A push looks
hung, and one was killed while it was still running. The same checks take about 3 minutes in
CI on Linux.

**Reproduction** (Windows 11, 16 CPUs, 2026-12-08, `main` at `7040c29d`):
`python -m pytest tests/publisher -q -p no:cacheprovider --durations=40` reported
`684 passed in 672.92s (0:11:12)`. That is the second pytest pass of `ci_check`, and it runs
serially.

**Root cause.** The suite runs serially and spends its time waiting on real child processes
(`git push` running the sandbox pre-commit hook at 2.9 s each, venv builds at 14–18 s), not on
CPU. A profile of `test_init_config.py::test_update_keeps_consumer_bytes` attributes 10.0 s of
13.6 s to `subprocess.run`. The 40 slowest tests account for about 300 s; the rest is a tail
of 1–3 s tests. No single subprocess is at fault: one bare spawn costs 23–58 ms.

**Observed fix.** Both passes ran with `pytest-xdist` 3.8.0 and `-n auto` in a scratch venv
built from `requirements-dev.txt`. The process pass went from 22 s to 11 s
(`289 passed, 1 skipped in 9.62s`), and the product pass from 673 s to 169 s
(`683 passed … in 166.88s`). The one failure in that run was
`test_openspec_valid.py`: it validates `openspec/`, and this change had just been created
there with no artifacts yet. The person approved the new dev dependency on 2026-12-08.

## What Changes

- `ci_check`'s pytest check runs each of its pytest passes across worker processes, one per
  CPU (`-n auto`). The hook and CI keep running the same tests with the same configuration;
  only how the tests are scheduled changes.
- `pytest-xdist` becomes a dev dependency of this repository (one top-level pin in
  `requirements-dev.in` and `requirements-dev.txt`).

## Capabilities

### New Capabilities

### Modified Capabilities
- `implementation`: adds the requirement "ci_check runs the tests in parallel".

## Impact

- Edited: `.agent-process/scripts/ci_check.py` (`check_pytest`),
  `.agent-process/requirements-dev.in`, `.agent-process/requirements-dev.txt`,
  `tests/agent_process/test_ci_check.py`, `openspec/specs/implementation/spec.md` (via archive).
- No consumer change: `ci_check.py` and `requirements-dev.*` live under `.agent-process/`.
  They are not shipped by `skills/agent-process/`, and a consumer declares its own `test`.
