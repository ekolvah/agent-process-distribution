## Why

A dispatched task-readings run fails before any job, so no PR can be recorded again.
Reproduction: `gh workflow run task-readings.yml -f pr=551` → run 48236515141 fails with
`.github/workflows/task-readings.yml (Line: 25, Col: 11): Unexpected value '551'`; the
dispatches for 529, 541, 548 and 549 fail the same way, while the merged-PR run records (PR
555's row, run 48235975064).

Root cause: the caller passes `pr: ${{ github.event.pull_request.number || inputs.pr }}` to a
callee that declares `pr` as `type: number`. On a dispatch the operand `inputs.pr` reaches the
callee as the string `'551'`, which the platform rejects for a number input. The installer's
template renders the same line for every adopter.

## What Changes

- The caller converts the PR number to a number on both triggers (design D1), in this
  repository's caller and in the installer's template.
- After merge, the failed rows are recorded again (task 5.3).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None: `distribution` already requires the caller to pass the PR number on a dispatch and
`measurement` already requires a dispatch to re-record a row; this change makes the
implementation meet them (`skip_specs: true`).

## Impact

- Edited: `.github/workflows/task-readings.yml`,
  `skills/agent-process/templates/task-readings.yml`, `tests/publisher/test_init.py`.
- Adopters get the fixed caller from the next release's `init` upgrade of the managed file.
