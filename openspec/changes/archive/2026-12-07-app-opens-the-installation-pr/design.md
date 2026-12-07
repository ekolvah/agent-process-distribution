## Context

`onboarding.Target` has two runners. `gh` serves only the three writes (issue create, PR
create, PR body edit). `gh_json` serves the reads. `init._run` binds both to the session's
inherited environment (`env=None`, `_gh_json(..., session=True)`); every other `gh` call of
`init` runs as `person_env()` or names its `env` (`manual.Target`). `app_token.login(commands,
home, app, directory)` stores the installation in a directory and logs a token narrowed to the
repository into it as the only `github.com` account of `gh`, which is what the session-start
hook does with the session's directory. `post_merge.steps` already reads the installation
through `manual.installation`.

## Goals / Non-Goals

**Goals:** the installation and upgrade PRs are the App's whenever its installation reads,
from any session, so the person's approval merges them. A run that would open a PR nobody can
approve stops before it writes.

**Non-Goals:** re-authoring a PR a person already opened under an approval ruleset (close it,
delete the branch, rerun). The App approving the person's PR, the v3.35.0 workaround: the
agent's approval would stand in for the person's review (ADR 0050 D2).

## Standard approach

- Installation token narrowed by `repositories`:
  <https://docs.github.com/en/rest/apps/apps#create-an-installation-access-token-for-an-app>,
  already used by `app_token._mint` (ADR 0050 D3).
- `gh` takes its account from `GH_CONFIG_DIR` when `GH_TOKEN` and `GITHUB_TOKEN` are unset:
  <https://cli.github.com/manual/gh_help_environment>.
- Activity with an installation token is the App's: "API requests made by an app installation
  are attributed to the app" (<https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation>).
  No PR of this repository's App was created that way yet, so test 1 asserts the identity the
  call carries and the first upgrade after the change checks `gh pr view --json author`.
- The author's approval does not count toward a required review (ADR 0050 D2), observed again on
  trailer-search#27.

## Decisions

- **D1 — explicit identity for every onboarding call.** `_gh_json` loses `session`, so the
  onboarding reads run as `person_env()` like every other read. `init` binds `onboarding.Target.gh`
  to a writer: the App's when the installation read, else `person_env()`. `onboarding.py` keeps
  its runners; only `init.py` chooses the identity, so a stale `GH_CONFIG_DIR` from another
  project can no longer pick the author silently (§IV).
  *Alternative:* keep the session's identity and print a `conflict` when the active account is
  the person's. Less code, but every run outside the consumer's own session would still stop,
  and the fix is work for the person.
- **D2 — a lazy mint.** `_run` reads `manual.installation(target)` itself; `post_merge.py` is
  unchanged (passing the result in would save one GET, the same saving declined below). The
  App's writer calls `app_token.login` on its first write, with the `Commands` adapter extracted
  from `manual.installation`, into a `tempfile.TemporaryDirectory` that `_run` enters through an
  `ExitStack` *without* `ignore_cleanup_errors`: a failed removal would leave a live token on
  disk, so it raises and the run exits non-zero naming the directory. A dry-run never writes, so
  it mints nothing. A failed mint raises `InstallError`: no fallback to the person; a rerun
  resumes from observed state.
  *Alternative:* `login(found=...)` to skip its own installation read. Rejected: it edits
  `app_token`, which `tls-verifies-a-partial-chain` also edits, to save one GET.
- **D3 — conflict instead of an unmergeable PR.** When the installation does not read, `_run`
  looks the approval ruleset up by name with `activate_protection.named(gh, repo, name)`,
  extracted from `activate_protection.plan`, the name taken from `post_merge.APPROVAL`. The
  reason (the ruleset exists; `cannot read: ...`; or the `Refusal` `named` raises for duplicate or
  non-repository rulesets of that name), followed by the remedy (install the App per Install's
  Prepare), goes to `onboarding.Target.unapprovable`,
  and `_pr_step` turns a step that would be `planned` into `conflict` with it. *Init fails
  closed* then exits 2 before the first write. An open PR whose body is `unchanged` stays
  `unchanged`.
- ADR 0050 D6 is amended in place: `init` opens the installation and upgrade PRs as the App when
  its installation reads, otherwise as the person.

**Lost proofs:** none. The session's identity never proved who authored the PR.

## Risks / Trade-offs

- A confirmed run that writes onboarding mints one more token (expires within an hour, its
  directory removed at exit). The mint shares `app_token`'s TLS path, so the partial-chain
  defect also hits it, visibly (D2).
- The conflict carries its remedy, so SKILL.md's Install text is unchanged.
- Migration: none; the next upgrade of each consumer takes the new path. Rollback: revert.
