## Context

`test_task_readings_caller_render` pins the template's `pr` line and that this repository's
caller equals the template but for the callee ref.

## Standard approach

GitHub's expressions reference
(https://docs.github.com/en/actions/reference/workflows-and-actions/expressions): "For
numerical comparison, the `fromJSON()` function can be used to convert a string to a number."
`format` replaces each `{N}` of its string with the value of the argument.

## Decisions

- **D1 — one conversion for both triggers.** `pr: ${{ fromJSON(format('{0}',
  github.event.pull_request.number || inputs.pr)) }}`: `format` yields a string on both
  triggers, `fromJSON` turns it into the number the callee declares. It rests on documented
  functions only. Alternatives: `github.event.pull_request.number || fromJSON(inputs.pr)`
  (the merged-PR path would rely on `||` never evaluating `fromJSON('')`, which the reference
  does not document and nothing observes before merge); declaring the callee's `pr` as
  `string` (changes the callee interface adopters are pinned to, and their merged-PR callers
  pass a number).
- **D2 — verify on the platform before merge.** Dispatch this branch's caller; the callee
  stays `@main`, so the run isolates the fix (task 4.1).

## Risks / Trade-offs

- The merged-PR path of the new expression is not observable before merge. Catcher: this PR's
  own `pull_request` run of `task-readings.yml` (task 5.3), a red run with no row; rollback
  is reverting the two lines.
