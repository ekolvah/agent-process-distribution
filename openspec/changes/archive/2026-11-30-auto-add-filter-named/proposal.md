## Why

Tracking issue 528. Reproduction (the person's observation, 2026-11-30): after `init` in a
consumer, the person enables *Auto-add to project* on the copied Project as the
`project-workflows` row says, and only `bug`-labelled issues reach the board. No test can
capture it: the API exposes a workflow's `name` and `enabled` only
(ADR 0027, "Workflows are read-only in the API").

Root cause: the row names the workflow's target and no filter —
`enable Auto-add to project (this repository)` (`skills/agent-process/scripts/manual.py`,
`WORKFLOWS`). `gh project copy` drops the workflow, filter included
(`tests/publisher/init_harness.py`, observed 2026-09-30), so the filter is whatever the person
leaves in the UI. The template's filter is `is:issue,pr is:open` (ADR 0027, observed on
Project 4). GitHub's page on the workflow documents no default filter; the observed
bug-only result is the person's.

## What Changes

- The `project-workflows` row names the filter: `Auto-add to project (this repository,
  filter is:issue,pr is:open)`.
- The `distribution` requirement *Project UI actions are printed, not performed* states it.

## Capabilities

### New Capabilities

### Modified Capabilities
- `distribution`: the workflows row names the *Auto-add to project* filter.

## Standard approach

GitHub's auto-add filter is set in the Project UI only
(https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/adding-items-automatically:
"type the filter criteria you want items to match"); no API sets it, so naming the value in
the printed step is the available fix. `design.md` is skipped: one string, no decision.

## Impact

- Edited: `skills/agent-process/scripts/manual.py`, `tests/publisher/test_init_remote.py`,
  `openspec/specs/distribution/spec.md` (on archive).
- A consumer that already enabled the workflow with another filter gets no row (the filter is
  unreadable); its person corrects the filter in the UI.
