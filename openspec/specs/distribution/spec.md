# distribution Specification

## Purpose
How the agent process reaches a consumer project and this repository itself, and what
footprint it leaves there.

## Requirements

### Requirement: This repository dogfoods its own process
This repository SHALL expose the shared Claude plugin/skill package that its installer installs
in consumers, and its `.claude/settings.json` SHALL declare the marketplace and enable no plugin,
as a consumer's does. Its `CLAUDE.md` SHALL import `@skills/agent-process/always-on.md`, the
source of the rules file a consumer gets. Repository sessions and publisher tests SHALL exercise
the shared skill source, its portable scripts, its installer and templates, its OpenSpec rule
pointers, and its package-version identity. Repository-only settings and v1 process files
SHALL NOT be represented as part of the portable package.

#### Scenario: Process change
- **WHEN** the shared procedure, a portable script, the installer or a template, a rule pointer, or package metadata changes
- **THEN** this repository's own sessions and publisher tests exercise the changed package source while its delivery gates remain intact

#### Scenario: Repository settings
- **WHEN** the publisher tests read this repository's `.claude/settings.json`
- **THEN** it declares `agent-process-marketplace`, runs the skill check at session start, and has no `enabledPlugins` entry for `agent-process@agent-process-marketplace`

#### Scenario: Repository instructions
- **WHEN** the publisher tests read this repository's `CLAUDE.md`
- **THEN** one of its lines is `@skills/agent-process/always-on.md`

### Requirement: The installed footprint is closed
A confirmed installer run SHALL change only the pinned OpenSpec output, the marker-owned
block of `openspec/config.yaml`, the managed `.github/workflows/agent-process.yml`, the
managed `.github/workflows/agent-review.yml`, the managed
`.github/workflows/task-readings.yml`, the managed `.github/workflows/auto-merge.yml`, one
marker-owned Dependabot entry, the
marker-owned block of `.pre-commit-config.yaml` — the whole file when the run creates it —, the
seeded `.github/agent-process-quality.json`, the skill
check `.claude/agent-process-check.py`, the managed rules file `.claude/rules/agent-process.md`,
in `.claude/settings.json` the
`agent-process-marketplace` entry of `extraKnownMarketplaces`, one `hooks.SessionStart` entry
that runs the skill check, and the removal of an `enabledPlugins` entry for
`agent-process@agent-process-marketplace` that is `true`, and, outside the working tree, the
pre-push hook of this clone that `pre-commit install --hook-type pre-push` writes. Every other
consumer file, key, and hook entry SHALL keep its content, and no publisher file is copied into
the consumer.

#### Scenario: Fresh repository
- **WHEN** a confirmed run installs into a fresh repository
- **THEN** the changed paths are exactly the pinned OpenSpec output and those eleven files, and only the owned marketplace entry and the owned `SessionStart` entry are added, with no `enabledPlugins`

#### Scenario: Installation of another release
- **WHEN** a confirmed run installs into a repository that carries the owned content of another release, including its `enabledPlugins` entry for the plugin, and consumer content beside it, including its own `SessionStart` hooks and another plugin's `enabledPlugins` entry
- **THEN** only the owned block, files, marketplace entry, and hook entry change, the plugin's `enabledPlugins` entry is removed, and every consumer byte outside them is identical

### Requirement: Init previews the requested release
`init --dry-run` SHALL print the plan of the requested release, one line per transition
marked `planned`, `unchanged`, or `conflict`, and SHALL leave no persistent state in the
consumer repository or the user profile. When the requested version differs from the
running installer's, the plan, its output, and its exit code SHALL come from the requested
release's own installer, run from a temporary checkout that is removed afterwards.

#### Scenario: Dry-run of another version
- **WHEN** an installer of one version runs `--dry-run --version` of another version
- **THEN** the output and exit code are the requested release's own dry-run, and the consumer repository and user profile are byte-identical before and after

### Requirement: Confirmation selects the release first
`init --confirm` of a version other than the running installer's SHALL run the requested
release's installer from a temporary checkout of its tag, removed afterwards, before it writes
any consumer file, and the consumer files SHALL be composed by that release's installer from
that release's templates. The running installer SHALL write nothing in the user profile.

#### Scenario: Confirmed upgrade
- **WHEN** an installer of one version runs `--confirm --version` of another version
- **THEN** every consumer write comes from the requested release's installer, and its temporary checkout no longer exists afterwards

#### Scenario: Confirmed install of the running release
- **WHEN** an installer runs `--confirm` of its own version
- **THEN** the user profile is byte-identical before and after

### Requirement: Init reconciles from observable state
Each transition SHALL be decided from the state it observes, so a rerun of the same version
writes nothing and a retry after an interrupted run performs every unfinished transition
exactly once and no completed one again.

#### Scenario: Retry after an interrupted write
- **WHEN** a confirmed run stops after any one of its persistent writes and is run again
- **THEN** the retry reports each completed transition `unchanged`, performs each unfinished one once, and ends in the same state as an uninterrupted run

### Requirement: Init fails closed on inputs it does not own
A target the installer does not own — a consumer-owned file or key, or malformed ownership
markers — SHALL be reported as `conflict` and the run SHALL exit non-zero before it writes
any consumer file.

#### Scenario: Target the installer does not own
- **WHEN** a dry-run or confirmed run meets a target the installer does not own
- **THEN** it prints `conflict` for that target, exits non-zero, and no consumer file has changed

### Requirement: Init's remote writes are the Project and the installation PR
A confirmed run's only GitHub writes SHALL be one copy of the template Project, one link of a
Project to the repository, with `--area` the linked Project's `Area` options and area views as
*Init replaces the template's areas* states, the writes of *Init opens the installation
PR*: one issue, one push of the installation branch, one PR, and, in a repository with no
commits, one push of a commit with no files to the default branch, and the writes of *Init runs
the post-merge steps*. The installer SHALL NOT otherwise create, update, or delete a ruleset,
branch protection, required check, secret, collaborator, any other Project field, option or
role, Status, repository setting, or a workflow on the default branch, and SHALL NOT otherwise
commit to or push the default branch. A dry-run SHALL issue no GitHub write and SHALL make no
branch, commit, or push.

#### Scenario: Confirmed run
- **WHEN** a confirmed run without `--area` completes in a repository with commits, before the installation PR merges
- **THEN** every GitHub command it issued is a read, the Project copy, the Project link, the issue creation, or the PR creation, its only push is of the installation branch, and the default branch is unchanged locally and on `origin`

#### Scenario: Post-merge run
- **WHEN** a confirmed run with an agent account completes after the installation PR merged
- **THEN** every GitHub command it issued is a read or a write of *Init runs the post-merge steps*, and it made no push

#### Scenario: Dry-run
- **WHEN** a dry-run completes, with or without `--area` or an agent account
- **THEN** every GitHub command it issued is a read, and the consumer repository has no new branch, commit, or push

### Requirement: Init provisions one linked Project
A confirmed run SHALL end with exactly one Project linked to the repository. It SHALL reuse
a Project already linked; otherwise reuse the one open, unlinked Project of the repository's
owner titled `<repository name> agent process`; otherwise copy the template Project under
that title; and then link it. Several linked Projects, several such candidates, or a
same-titled Project that is closed or linked elsewhere when no candidate is reusable SHALL be
reported as `conflict`, and the run SHALL exit non-zero before its first write.

#### Scenario: No Project yet
- **WHEN** a confirmed run meets a repository with no linked Project and no same-titled Project of its owner
- **THEN** it copies the template once under the repository's title and links that copy

#### Scenario: Unlinked copy exists
- **WHEN** no Project is linked and exactly one open, unlinked same-titled Project exists
- **THEN** the run links it and copies nothing

#### Scenario: Ambiguous Projects
- **WHEN** several Projects are linked, several same-titled candidates exist, or the only same-titled Project is closed or linked elsewhere
- **THEN** a dry-run or confirmed run prints `conflict` naming them, exits non-zero, and has written nothing locally or remotely

### Requirement: Project provisioning is recoverable
A retry after a copy or link that failed, or that took effect while its command reported
failure, SHALL decide from the observed Projects and SHALL NOT create a second copy.

#### Scenario: Link failed after the copy
- **WHEN** the copy succeeds, the link fails, and the run is repeated
- **THEN** across both runs the template is copied once and the link is attempted twice, and the copy ends linked

#### Scenario: Link output lost
- **WHEN** the link takes effect but its command reports failure, and the run is repeated
- **THEN** the retry reports the Project linked as `unchanged` and issues no copy and no link

### Requirement: Project UI actions are printed, not performed
A run SHALL print, as `manual`, enabling the template's built-in workflows the linked Project
lacks or has disabled — naming only those, and for *Auto-add to project* the template's filter
`is:issue,pr is:open` — and, while a linked Project other than the template
has the template's `Area` options or no `Area` field, replacing the options and area views with
the consumer's own, naming `--area` for the template's options; and `init` SHALL issue no
command that changes the visibility or the workflows, nor, without `--area`, the fields or views.

#### Scenario: Manual actions
- **WHEN** a confirmed run without `--area` completes after copying and linking the template Project
- **THEN** its output carries the `project-workflows` and `project-areas` `manual` rows, the workflows row names `Auto-add to project` with the filter `is:issue,pr is:open` and no other workflow, the areas row names `--area`, and no command it issued changes a Project's visibility, workflows, fields or views

### Requirement: The quality callee runs the declared commands
The reusable workflow `quality.yml` SHALL take no input and SHALL read `setup`, `test` and
`checks` from `.github/agent-process-quality.json` of the PR's checkout. A job SHALL verify
that the PR links its issue. When `checks` is declared, its output SHALL be a JSON array of
check names, and each name SHALL run `setup` when one is declared and then `test --only <name>`
on the PR's checkout, in a job of its own named after the check. A failing check job SHALL NOT
cancel another. Without `checks`, one job SHALL run `setup` and then `test`. When the file is
absent, the run SHALL execute no command of the PR and SHALL show a warning annotation saying
that no quality command is declared and the run tests nothing. A declaration that is not valid
JSON, is not an object, holds a `test` that is missing, blank or not a string, a `setup` or
`checks` that is not a string, or a value with a line break, SHALL fail the run with an error
naming the fault. The job
`quality` SHALL succeed only when the link job, the listing job, and every check job succeeded,
and SHALL fail otherwise, including when one of them was skipped or cancelled.

#### Scenario: Consumer test fails
- **WHEN** the declared `test` exits non-zero on a PR that links its issue
- **THEN** the `quality` job fails

#### Scenario: One check fails
- **WHEN** the declaration gives `checks`, and on a PR that links its issue one listed check exits non-zero
- **THEN** that check's job fails, every other listed check's job runs to its own conclusion, and the `quality` job fails

#### Scenario: Listing fails
- **WHEN** the declared `checks` command exits non-zero or prints anything but a non-empty JSON array of check names
- **THEN** the `quality` job fails

#### Scenario: No declaration
- **WHEN** a PR that links its issue has no `.github/agent-process-quality.json`
- **THEN** the run shows a warning annotation that no quality command is declared, runs no command of the PR, and the `quality` job succeeds

#### Scenario: Malformed declaration
- **WHEN** the declaration is not a JSON object with a non-blank string `test`, its `setup` or `checks` is not a string, or a value holds a line break
- **THEN** the run fails with an error naming the declaration file and the fault

### Requirement: Callers reach the quality callee
A caller job of `quality.yml` SHALL be named `agent-process`, so the check reports as
`agent-process / quality`, and SHALL pass no input. A consumer caller SHALL call it at an
immutable release tag `@v<version>`. The publisher caller SHALL call it by a same-repository
`./` path, which takes caller and callee from the same commit.

#### Scenario: Consumer render
- **WHEN** the installer renders the managed caller for release `<version>`
- **THEN** its one job `agent-process` calls `ekolvah/agent-process-distribution/.github/workflows/quality.yml@v<version>` with no input

#### Scenario: Publisher PR
- **WHEN** a PR of this repository runs its workflows
- **THEN** `agent-process / quality` runs `python .agent-process/scripts/ci_check.py` from the callee at the PR's own commit

### Requirement: Protection activation observes quality first
`activate_protection` SHALL exit non-zero before any GitHub write unless two things hold.
The default branch SHALL carry `.github/workflows/agent-process.yml` and
`.github/workflows/agent-review.yml`. The current head of the given PR against the default
branch SHALL have a check run `agent-process / quality` and a check run
`agent-review / agent-review`, each concluded `success` from the GitHub Actions app. The run
SHALL require both contexts, each bound to the integration ID of the app that reported it.

#### Scenario: Caller absent
- **WHEN** the default branch has no `.github/workflows/agent-process.yml` or no `.github/workflows/agent-review.yml`
- **THEN** the run names the missing caller, exits non-zero, and every GitHub command it issued is a read

#### Scenario: Context not observed
- **WHEN** the PR's base is not the default branch, or its current head has no `agent-process / quality` check run, or that run did not succeed, or another app reported it
- **THEN** the run names what it observed on that head, exits non-zero, and every GitHub command it issued is a read

#### Scenario: Review caller present
- **WHEN** the default branch carries both callers and the PR head has successful `agent-process / quality` and `agent-review / agent-review` runs from GitHub Actions
- **THEN** the planned ruleset requires both contexts, each with that app's integration ID

#### Scenario: Review context not observed
- **WHEN** the default branch carries both callers and the PR head has no successful `agent-review / agent-review` run from GitHub Actions
- **THEN** the run names what it observed for that context, exits non-zero, and every GitHub command it issued is a read

### Requirement: Activation previews every remote write
A run SHALL print one line per ruleset transition, marked `planned`, `unchanged`, or
`conflict`. A rollback command SHALL follow each `planned` line. The run SHALL print the
required contexts of classic branch protection as read. A dry-run SHALL issue only GitHub
reads.

#### Scenario: Dry-run
- **WHEN** a dry-run completes on a repository whose ruleset differs from the process ruleset
- **THEN** it prints the `planned` update and its rollback command, prints the classic protection read, and every GitHub command it issued is a read

### Requirement: Activation converges one ruleset
A confirmed run SHALL leave exactly one repository ruleset named `agent-process default
branch`. It SHALL create that ruleset when none exists. It SHALL update the ruleset in place
when an owned field differs, and write nothing when all owned fields are equal. Several
rulesets with that name, or one whose source is not the repository, SHALL be a `conflict`,
and the run SHALL exit non-zero before its first write. The run SHALL NOT write classic
branch protection.

#### Scenario: No ruleset yet
- **WHEN** a confirmed run meets a repository with no ruleset of that name
- **THEN** it creates one ruleset and writes nothing else

#### Scenario: Live ruleset differs
- **WHEN** the one ruleset of that name requires another context
- **THEN** a confirmed run updates that ruleset under the same ID and creates none

#### Scenario: Rerun
- **WHEN** a confirmed run is repeated after it succeeded
- **THEN** it reports the ruleset `unchanged` and issues no write

#### Scenario: Ambiguous rulesets
- **WHEN** two rulesets carry the process name, or the one that does is not repository-owned
- **THEN** a dry-run or confirmed run prints `conflict` naming them, exits non-zero, and has issued no write

### Requirement: Activation reads back what it wrote
After a write, the run SHALL read the ruleset back and SHALL exit non-zero on the first
field that differs, and name it. The checked fields are the default-branch ref, active
enforcement, the pull request, deletion, and non-fast-forward rules, the empty bypass list,
the strict policy, and the exact set of required contexts, each with its integration ID, in
any order.

#### Scenario: Read-back mismatch
- **WHEN** the ruleset read after a write lacks a barrier rule, has a bypass actor, requires another context or integration, or lacks or adds a context
- **THEN** the run exits non-zero and names that field

#### Scenario: Read-back reorders contexts
- **WHEN** the ruleset read after a write returns the written contexts in another order
- **THEN** the read-back passes, and a later dry-run prints `unchanged`

### Requirement: A context the PR cannot change gates every head
Every head of this repository SHALL be gated by a required context that the PR cannot
change: `agent-review / agent-review`, which reviews that head. A required context that runs
the PR's own driver, `agent-process / quality`, SHALL be required only beside it. Each PR
SHALL run each check of the quality driver once.

#### Scenario: PR weakens its own driver
- **WHEN** a PR of this repository changes the driver that `agent-process / quality` runs
- **THEN** the contexts the repository declares required for that head still include `agent-review / agent-review`

#### Scenario: Quality runs once per PR
- **WHEN** a PR of this repository opens or receives a push
- **THEN** only jobs of the `agent-process` caller execute the quality driver on its head, and each check of its registry runs in exactly one of them

### Requirement: Package paths resolve in a consumer
A file of the package — the skill directory, `agents/`, and `commands/` — SHALL NOT name a
path under the publisher's `.agent-process/` root, and no relative Markdown link of a skill
file SHALL leave the skill directory. The principles the architect review applies SHALL be a
file of the skill directory. A plugin agent SHALL name each package file by its path in the
skill directory, from the repository root, and SHALL name `${CLAUDE_PLUGIN_ROOT}` as the root
where the repository has no skill directory.

#### Scenario: Publisher-only path in the package
- **WHEN** a package file names a `.agent-process/` path, a skill file links a relative target outside the skill directory, or a plugin agent names a path in the skill directory that is not a package file or names no `${CLAUDE_PLUGIN_ROOT}` fallback
- **THEN** the publisher tests fail and name that file and path

### Requirement: A Claude session start reports a missing skill
The installed skill check SHALL read `claude plugin list --json`. When an enabled install of
`agent-process@agent-process-marketplace` of a scope other than user has a project path equal to
the project directory ignoring case, it SHALL exit 0 with a `systemMessage` for the person naming
`agent-process project-scope install applies`, the Install URL the hook passes it, and, for each
such install, its version and the command that removes it: `cd /d "<projectPath>"` (a path with a
drive letter) or `cd "<projectPath>"` (any other path) with the install's exact `projectPath`
spelling, followed by `&& claude plugin uninstall agent-process@agent-process-marketplace --scope
<its scope>`; and an `additionalContext` telling the agent to tell the person. Otherwise it SHALL
pass silently only when exactly one enabled user-scope install exists and it holds
`skills/agent-process/SKILL.md`. In every other case, including a missing or failing CLI,
unparsable output, or an error of the check itself, it SHALL exit 0 with a `systemMessage` for the
person naming `agent-process skill not loaded`, the reason, and the Install URL (the Install
section of the installed release's skill), and an `additionalContext` telling the agent not to
reconstruct the skill; when no enabled user-scope install exists, the reason SHALL name `claude
plugin install agent-process@agent-process-marketplace`.

#### Scenario: Skill loaded
- **WHEN** exactly one enabled user-scope install holds the skill and no other-scope install applies to the project
- **THEN** the check prints nothing and exits 0

#### Scenario: Project-scope install applies
- **WHEN** a user-scope install and two project-scope installs of the project whose `projectPath` differs only in drive-letter case are listed
- **THEN** the output names `agent-process project-scope install applies`, not `agent-process skill not loaded`, the Install URL, and for each project-scope install `cd /d "<its projectPath>" && claude plugin uninstall agent-process@agent-process-marketplace --scope project` with that install's spelling

#### Scenario: Skill not loaded
- **WHEN** no enabled user-scope install exists, several distinct ones exist, or the one that exists lacks `skills/agent-process/SKILL.md`
- **THEN** the check exits 0 and its output names `agent-process skill not loaded`, the reason, and the Install URL, to the person and to the agent, and a missing user-scope install's reason names `claude plugin install agent-process@agent-process-marketplace`

#### Scenario: Check cannot decide
- **WHEN** the `claude` CLI is missing, exits non-zero, prints output that is not the expected JSON, or the check raises
- **THEN** the check exits 0 with the `agent-process skill not loaded` marker naming that reason

### Requirement: Delivery entry scripts refuse release drift
The installer SHALL record the installed release as the line `# agent-process release: <version>`
in its `openspec/config.yaml` block. `finish_propose` and `start_change` SHALL read that
line before any other step and, when it is absent, not a `<major>.<minor>.<patch>` version, or
different from the release of the running skill, exit 2 without a GitHub call, naming both
releases and the fix: re-run Install with the running skill (`/agent-process:init`) when the
project's release is absent, unparsable or older, or `claude plugin update
agent-process@agent-process-marketplace` with the install's scope and a session restart when the
skill's release is older, never a marketplace ref pinned to a release tag. Scripts run from
`skills/agent-process/scripts` under the repository root SHALL skip the comparison.

#### Scenario: Release recorded
- **WHEN** a confirmed installer run writes the `openspec/config.yaml` block
- **THEN** the block holds `# agent-process release: <version>` of the installed release

#### Scenario: Release drift
- **WHEN** `finish_propose` or `start_change` runs from a skill outside the repository's `skills/agent-process/scripts` and the recorded release is absent, unparsable, older or newer than the skill's
- **THEN** it exits 2 before any GitHub call, and its message names both releases and the fix for that direction, `/agent-process:init` for an absent, unparsable or older project release

#### Scenario: Publisher checkout
- **WHEN** either script runs from `<root>/skills/agent-process/scripts` of a repository whose config records no release
- **THEN** it proceeds past the comparison

### Requirement: Releases go through release-please
A release SHALL be cut by `release-please` alone: a scheduled run once a day at 00:17 UTC, and
a run the person dispatches by hand, SHALL open or update one release PR whose version follows
the Conventional Commit types on `main` since the last release, and that PR SHALL move every
version place — `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `VERSION` in
`skills/agent-process/scripts/init.py` and the release manifest — to that version in one
commit. A scheduled or dispatched run SHALL update an open release PR onto the current `main`
even when its release notes are unchanged. A run started by a push to `main` SHALL neither open
nor update the release PR. The release PR SHALL be opened with a token whose events start
workflows, so the required contexts run on it. The release workflow SHALL approve the PR it
opened or updated with the workflow's own `GITHUB_TOKEN`, and then enable auto-merge with
squash on it with the release token. The repository SHALL allow auto-merge and allow GitHub
Actions to approve pull requests; a failure of either step SHALL fail the workflow run. A run
that opens or updates no release PR SHALL succeed without approving or enabling auto-merge.
Merging the release PR SHALL create the tag `v<version>` and its GitHub Release; no person or
script sets a release tag by hand.

#### Scenario: Version places agree
- **WHEN** the tests run on any head, including a release PR's
- **THEN** every version place equals the version of the release manifest, and the release-please configuration names each place

#### Scenario: Release PR opened or updated
- **WHEN** the scheduled run or a run the person dispatches by hand opens or updates the release PR
- **THEN** `github-actions` approves that PR and auto-merge with squash is enabled on it, or the workflow run fails

#### Scenario: No release PR change
- **WHEN** the release workflow runs and opens or updates no release PR
- **THEN** the workflow run succeeds and the approval and auto-merge steps are skipped

#### Scenario: Push to main
- **WHEN** a push to `main` starts the release workflow
- **THEN** the run opens or updates no release PR, so a feature merged during the day leaves the release PR as the last scheduled or dispatched run left it

#### Scenario: Release PR behind main
- **WHEN** the scheduled run finds an open release PR whose release notes are unchanged while `main` moved
- **THEN** it updates that PR onto the current `main`, and the run approves it and enables auto-merge again

#### Scenario: Release PR merged
- **WHEN** the release PR of version `<version>` merges once its required checks pass
- **THEN** the tag `v<version>` and a GitHub Release of that tag exist on the merge commit

### Requirement: The consumer review caller runs at the release tag
The installer SHALL render a managed `.github/workflows/agent-review.yml` whose one job
`agent-review` runs on `pull_request` of types `opened` and `synchronize`, calls
`ekolvah/agent-process-distribution/.github/workflows/reusable-agent-review.yml@v<version>`,
and passes only the repository secret `CLAUDE_CODE_OAUTH_TOKEN` as the callee's
`claude_code_oauth_token` and no input, so the check reports as `agent-review / agent-review`.

#### Scenario: Review caller render
- **WHEN** the installer renders the review caller for release `<version>`
- **THEN** its one job `agent-review` calls `reusable-agent-review.yml@v<version>` on `opened` and `synchronize` pull requests, with exactly the secrets the callee declares and no input

### Requirement: The review secret is set from the machine's token
While the repository's secret names can be read, a run SHALL print the transition
`review-secret` before `onboarding-push`: `unchanged` when the names include
`CLAUDE_CODE_OAUTH_TOKEN`, otherwise `planned` when `~/.claude/agent-process-review-token`
holds a non-blank token, which a confirmed run SHALL set as that secret with surrounding
whitespace removed. The token SHALL NOT appear in a command line or the output. A failed write
SHALL print an error naming `review-secret` and exit 1 before the push. `init` SHALL write a
secret or a variable only through a transition it printed.

While the secret is missing after the run and no `review-secret` transition was planned, the
run SHALL print one `manual review-secret` row naming the repository's Actions secrets page,
`claude setup-token` run in the person's own terminal, and saving the printed token to
`~/.claude/agent-process-review-token`, ending with
`(not found: ~/.claude/agent-process-review-token)` when the file is missing or blank, or
`(cannot read: <file>: <reason>)` when it cannot be read, in which case no step is planned.

#### Scenario: Secret set from the token file
- **WHEN** a confirmed run meets a repository without the secret and a token file holding a token
- **THEN** it prints `written review-secret` before `onboarding-push`, the secret's value is that token, no command line or output line carries the token, and no `manual review-secret` row is printed

#### Scenario: Secret planned
- **WHEN** a dry-run meets a repository without the secret and a token file holding a token
- **THEN** it prints `planned review-secret`, issues no command that writes a secret, prints no `manual review-secret` row, and no command line or output line carries the token

#### Scenario: Review prerequisites
- **WHEN** a dry-run or confirmed run meets a repository without the secret and no token file, a blank one, or one that cannot be read
- **THEN** it prints no `review-secret` transition, issues no command that writes a secret, and prints the `manual review-secret` row ending with `(not found: ~/.claude/agent-process-review-token)`, or `(cannot read: …)` for the unreadable file

#### Scenario: Readings prerequisites
- **WHEN** a dry-run or confirmed run completes on a repository with neither the variable `GRAFANA_URL` nor the secret `GRAFANA_SERVICE_ACCOUNT_TOKEN`, on a machine whose `~/.claude.json` configures no `grafana` MCP server and with no `~/.claude/agent-process-review-token`
- **THEN** its output carries one `manual task-readings` row naming that repository's Actions variables page, `gh variable set GRAFANA_URL -R <owner/repo>`, `gh secret set GRAFANA_SERVICE_ACCOUNT_TOKEN -R <owner/repo>`, `agent-process dashboard <owner/repo>` of that repository, Grafana's dashboard import and `(not found: grafana MCP server in ~/.claude.json)`, and no command it issued writes a secret or a variable

#### Scenario: Secret already set
- **WHEN** a run meets a repository whose secret names include `CLAUDE_CODE_OAUTH_TOKEN`
- **THEN** it prints `unchanged review-secret`, nothing writes the secret, and no `manual review-secret` row is printed

#### Scenario: Secret write fails
- **WHEN** a confirmed run's `gh secret set` of the review secret fails
- **THEN** it prints an error naming `review-secret`, exits 1, and pushes no installation branch

### Requirement: The marketplace follows the stable channel
The installer SHALL render the `agent-process-marketplace` declaration of
`.claude/settings.json` with the source `ref` `stable` and `"autoUpdate": true`, for every
release. A run SHALL print, as `manual`, the once-per-machine step that declares the
marketplace at `stable` in user settings, installs the plugin at user scope, and then sets
`"autoUpdate": true` on the marketplace's entry in user settings, while the machine's known
marketplace is not at `stable`, its auto-update is off, or the plugin has no user-scope
install. Auto-update SHALL be read from the `autoUpdate` of the marketplace's user-settings
entry when that entry sets one, else from that of its known-marketplace entry. `init` SHALL issue no command that changes plugin or marketplace state.

#### Scenario: Channel render
- **WHEN** the installer renders the settings of any release
- **THEN** the marketplace source's `ref` is `stable` and the marketplace entry's `autoUpdate` is `true`

#### Scenario: Machine channel step
- **WHEN** a dry-run or confirmed run completes on a machine without the marketplace
- **THEN** its output carries one `manual plugin-channel` row naming, in this order, `claude plugin marketplace add "ekolvah/agent-process-distribution#stable"`, `claude plugin install agent-process@agent-process-marketplace` and `"autoUpdate": true` in `~/.claude/settings.json`, the row names no `/plugin` step, and no command the run issued is a `claude` command

#### Scenario: Auto-update read from user settings
- **WHEN** a run completes with the known marketplace at `stable` and the plugin installed at user scope, and the user-settings entry of the marketplace sets `autoUpdate` to the opposite of its known-marketplace entry
- **THEN** its output carries a `manual plugin-channel` row exactly when the user-settings `autoUpdate` is not `true`

### Requirement: A release moves the stable channel
When the release workflow creates a release, it SHALL fast-forward the branch `stable` to the
commit that release tagged, with the token that tagged it. A failed or non-fast-forward update
SHALL fail the workflow run. A run that creates no release SHALL NOT change `stable`.

#### Scenario: Release created
- **WHEN** the release workflow creates the release of version `<version>`
- **THEN** it updates `refs/heads/stable` to the tagged commit without force, and a refused update fails the run

#### Scenario: No release
- **WHEN** the release workflow runs and creates no release
- **THEN** the `stable` update step is skipped

### Requirement: Dependabot leaves process refs to Install
The installer's marker-owned Dependabot entry SHALL ignore every dependency named
`ekolvah/agent-process-distribution` or under it.

#### Scenario: Dependabot render
- **WHEN** the installer writes its Dependabot entry
- **THEN** the `github-actions` entry ignores the dependency name pattern `ekolvah/agent-process-distribution*`

### Requirement: Skill commands run from a consumer root
Every script command a skill file prints SHALL be `agent-process <script>` followed by its
arguments, naming a script of the skill directory. The plugin SHALL ship `agent-process` as an
executable of its `bin/`, which SHALL run `python <script>.py` with the remaining arguments from
`skills/agent-process/scripts/` of the current directory when that file exists there, otherwise
from the plugin's own skill directory, and SHALL propagate the script's exit code. A missing or
unknown script name SHALL exit 2 naming the available scripts.

#### Scenario: Printed command in a consumer
- **WHEN** a command printed by a skill file runs through `agent-process` from a directory that has no `skills/agent-process/`
- **THEN** the named script of the plugin's skill directory runs with the printed arguments and its exit code is the command's

#### Scenario: Publisher checkout runs its own scripts
- **WHEN** `agent-process <script>` runs from a directory whose `skills/agent-process/scripts/<script>.py` exists
- **THEN** that file runs, not the plugin's copy

#### Scenario: Unknown script
- **WHEN** `agent-process` runs without a script name or with a name that is not a script of the skill directory
- **THEN** it exits 2 naming the available scripts and runs nothing

### Requirement: The plugin's component roots are closed
The plugin component roots at the top level of this repository — the default locations the
plugin reference lists: `.claude-plugin`, `skills/<name>`, a root `SKILL.md`, `commands`,
`agents`, `hooks`, `.mcp.json`, `.lsp.json`, `output-styles`, `workflows`, `themes`, `monitors`,
`bin`, and a root `settings.json` — SHALL be exactly `.claude-plugin`, `agents`, `bin`,
`commands`, `hooks`, and `skills/agent-process`. The installer SHALL render the
`agent-process-marketplace` source of `.claude/settings.json` without `sparsePaths`, and this
repository's own settings SHALL name none.

#### Scenario: Component roots
- **WHEN** the publisher tests read the top level of this repository
- **THEN** the component roots present are exactly `.claude-plugin`, `agents`, `bin`, `commands`, `hooks`, `skills/agent-process`, and any other fails naming it

#### Scenario: Settings render
- **WHEN** the installer renders the settings of any release, or the publisher tests read this repository's settings
- **THEN** the marketplace source has no `sparsePaths`

### Requirement: Init asks for no quality command
`init` SHALL take no test or setup command. The quality commands of a repository SHALL live in
its own declaration `.github/agent-process-quality.json`, a JSON object with a non-blank string
`test` and optional string `setup` and `checks`, each on one line. When the declaration is
absent and the run creates `.pre-commit-config.yaml`, the run SHALL classify a `quality`
transition, printed before the `pre-commit` transition, whose write seeds the declaration with a
`setup` that installs `pre-commit` and `pytest` without a version together with each of
`requirements.txt` and `requirements-dev.txt` that exists, in one install that fails the
command when it fails, and the `test`
`pre-commit run --hook-stage manual --all-files --show-diff-on-failure`. `init` SHALL write the
declaration in no other case and SHALL never change an existing one; while it exists, the run
SHALL print the `quality` transition `unchanged`. While the declaration is
absent or declares no valid `test` and the run plans no `quality` transition, the output of a
dry-run and of a confirmed run SHALL carry, before the `manual` rows, one status line starting
`quality: ` that names the declaration and says CI runs no tests until the declaration exists,
and no `manual` row about it. An existing
managed caller that passes a `test` input while the declaration declares no `test` SHALL be
reported as `conflict` naming that input, and the run SHALL exit non-zero before any write.

#### Scenario: Fresh install seeds the declaration
- **WHEN** a dry-run and then a confirmed run meet a repository with neither `.github/agent-process-quality.json` nor `.pre-commit-config.yaml`
- **THEN** the dry-run prints `planned quality` before `planned pre-commit` and writes nothing, the confirmed run writes the declaration with that `setup` and `test`, and neither output carries a `quality: ` line

#### Scenario: Project requirements own the tool versions
- **WHEN** the seeded `setup` runs where `requirements-dev.txt` pins `pytest` at a version other than its latest release
- **THEN** the installed `pytest` and each version the requirements pin are the pinned versions

#### Scenario: Install without tests
- **WHEN** a dry-run or confirmed run meets a repository with `.pre-commit-config.yaml` and without `.github/agent-process-quality.json`
- **THEN** it prints no `quality` transition, its output carries one `quality: ` line naming the declaration before any `manual` row and no `manual quality-command` row, and a confirmed run writes no declaration

#### Scenario: Declared quality command
- **WHEN** a dry-run or confirmed run meets a valid declaration of a `test`
- **THEN** its output carries `unchanged quality` and no `quality: ` line, and the declaration keeps its bytes

#### Scenario: Upgrade over a passed test command
- **WHEN** a run meets a managed caller that passes a `test` input and no declaration of a `test`
- **THEN** it prints `conflict` naming the passed command and the declaration file, exits non-zero, and no consumer file has changed

### Requirement: Init opens the installation PR
When a confirmed run changes a consumer file, it SHALL make the change on the branch
`agent-process/install-<version>` created from the default branch, commit it there, push that
branch to `origin`, and open one PR from it to the default branch whose body starts
`Closes #<N>`, where `<N>` is the open issue titled `Install agent-process <version>`, created only
when none is open. In a repository with no commits, it SHALL first push one commit with no files
to the default branch that the repository's settings name, and create the installation branch
from that commit. The written PR line SHALL name the PR's URL. A run that would change a consumer
file from a worktree with changes, from a branch other than the default or the installation
branch, while the installation branch exists but is not checked out, from a checkout with commits
of a repository with none, or from a checkout with no commits of a repository with commits, or on
the installation branch whose only PR was closed unmerged SHALL report `conflict` naming the
cause, before any write; no conflict line SHALL name an empty branch. A run that changes no
consumer file on the default branch, or runs on the installation branch after its PR is merged,
SHALL make no branch, commit, issue, push, or PR.

#### Scenario: Fresh install opens the PR
- **WHEN** a confirmed run installs from the clean default branch of a repository with no such issue
- **THEN** `origin` has the installation branch one commit ahead of the default branch carrying exactly the installer's changes, one open PR from it whose body starts `Closes #<N>` for the new open issue `Install agent-process <version>`, and the output names that PR

#### Scenario: Repository with no commits
- **WHEN** a dry-run and then a confirmed run install from a clean clone of a repository with no commits
- **THEN** the dry-run prints `planned onboarding-root` and writes nothing, and after the confirmed run the default branch on `origin` is one commit with no files and no parent, the installation branch is one commit ahead of it carrying exactly the installer's changes, and one open PR goes from it to the default branch

#### Scenario: Open issue is reused
- **WHEN** an open issue titled `Install agent-process <version>` exists before a confirmed run
- **THEN** the PR body starts `Closes #<N>` for that issue and no issue is created

#### Scenario: Nothing to install
- **WHEN** a confirmed run on the default branch changes no consumer file
- **THEN** it creates no branch, commit, issue, push, or PR

#### Scenario: Rerun after the merge
- **WHEN** a confirmed run is on the installation branch and its PR is merged
- **THEN** it reports each onboarding transition `unchanged` naming the merged PR, and creates no issue, push, or PR

#### Scenario: Unsafe starting point
- **WHEN** a run would change a consumer file from a worktree with changes, from another branch, while the installation branch exists but is not checked out, from a checkout with commits of a repository with none, or from a checkout with no commits of a repository with commits, or runs on the installation branch whose only PR was closed unmerged
- **THEN** it prints `conflict` naming the cause and no empty branch name, exits non-zero, and has made no write

### Requirement: A push runs the declared test
The pre-commit hook `quality` that this repository's `.pre-commit-hooks.yaml` declares SHALL run
at `pre-push` the `test` that `.github/agent-process-quality.json` of the pushed checkout
declares, once, through `bash`, with the names that `git rev-parse --local-env-vars` prints
and the environment pre-commit built for the hook removed from its environment, and SHALL exit
with that command's exit code. It SHALL run no
`setup` and no `checks`. Without the file it SHALL print that no quality command is declared and
the push checked nothing, and exit 0. A malformed declaration SHALL fail with an error naming the
fault. When `bash` or the git environment names cannot be found it SHALL exit 2 naming the
cause. This repository's `.pre-commit-config.yaml` SHALL run the same entry from its own commit.

#### Scenario: Declared test fails
- **WHEN** the declared `test` exits non-zero
- **THEN** the hook exits with that code and the push is refused

#### Scenario: No declaration
- **WHEN** the pushed checkout has no `.github/agent-process-quality.json`
- **THEN** the hook prints that no quality command is declared and exits 0

#### Scenario: Push from a linked worktree
- **WHEN** the hook runs with `GIT_DIR` and `GIT_INDEX_FILE` set
- **THEN** the declared `test` sees neither

#### Scenario: Declared test runs python
- **WHEN** pre-commit runs the hook and the declared `test` runs `python`
- **THEN** that is the interpreter the pusher's `PATH` names, not the hook's environment

#### Scenario: This repository's push
- **WHEN** this repository's `.pre-commit-config.yaml` is read
- **THEN** its hook `quality` runs `skills/agent-process/scripts/quality.py --hook` at `pre-push`

### Requirement: Init renders the pre-push hook
The owned block of `.pre-commit-config.yaml` SHALL reference the hook `quality` of
`https://github.com/ekolvah/agent-process-distribution` at `rev: v<version>`, and a file the run
creates SHALL also set `default_install_hook_types: [pre-push]`. An existing file without the
block SHALL be reported as `conflict`. A run SHALL classify a `pre-push` transition, printed
after every onboarding transition: `unchanged` while this clone has `core.hooksPath` unset and a
pre-push hook that pre-commit installed, otherwise `planned` when `core.hooksPath` is unset and
`pre-commit` is on `PATH`. A confirmed run SHALL perform it after the installation PR by running
`pre-commit install --hook-type pre-push` in the clone, and SHALL fail with exit 1 when the hook
it then reads is not one pre-commit installed. A planned `pre-push` transition alone SHALL NOT
make a branch, commit, issue, push, or PR. When this clone has `core.hooksPath` set or
`pre-commit` is not on `PATH`, the run SHALL print no `pre-push` transition and SHALL print a
`manual pre-push` row naming that reason, `git config --unset-all core.hooksPath` where it is
set, and then `pre-commit install --hook-type pre-push`. When `core.hooksPath` is set and the
hooks directory git uses holds entries other than `*.sample`, the reason SHALL name that
directory and those entries, say that git stops running them once `core.hooksPath` is unset,
and say to port them to `.pre-commit-config.yaml` as `repo: local` hooks first.

#### Scenario: Consumer render
- **WHEN** a confirmed run installs release `<version>`
- **THEN** `.pre-commit-config.yaml` references the hook `quality` at `rev: v<version>`, and pre-commit runs it at `pre-push`

#### Scenario: Consumer file without the block
- **WHEN** a run meets a `.pre-commit-config.yaml` without an agent-process block
- **THEN** it prints `conflict` for that file, exits non-zero, and no consumer file has changed

#### Scenario: Hook installed in this clone
- **WHEN** a dry-run and then a confirmed run complete in a clone without a pre-push hook, with `core.hooksPath` unset and `pre-commit` on `PATH`
- **THEN** the dry-run prints `planned pre-push` and leaves the clone without a hook, the confirmed run prints `written pre-push` after `onboarding-pr` and leaves a hook that pre-commit installed, and neither prints a `manual pre-push` row

#### Scenario: Install leaves no hook
- **WHEN** a confirmed run's `pre-commit install --hook-type pre-push` exits 0 but leaves no hook that pre-commit installed
- **THEN** the run prints no `written pre-push`, names the hook path, and exits 1

#### Scenario: Hook missing where nothing else is planned
- **WHEN** a confirmed run on the default branch changes no consumer file in a clone without a pre-push hook, with `core.hooksPath` unset and `pre-commit` on `PATH`
- **THEN** it prints `written pre-push`, and creates no branch, commit, issue, push, or PR

#### Scenario: Per-clone row
- **WHEN** a dry-run or confirmed run completes in a clone that has `core.hooksPath` set to a directory that does not exist, or where `pre-commit` is not on `PATH`
- **THEN** it prints no `pre-push` transition, writes no hook, and its output carries one `manual pre-push` row naming that reason and both commands, and no `repo: local`

#### Scenario: Per-clone row over existing hooks
- **WHEN** a dry-run or confirmed run completes in a clone whose `core.hooksPath` directory holds `commit-msg` and `pre-push.sample`
- **THEN** the directory is unchanged, and the one `manual pre-push` row names the directory, `commit-msg`, that git stops running it once `core.hooksPath` is unset, `.pre-commit-config.yaml`, `repo: local` and both commands, and not `pre-push.sample`

### Requirement: Manual rows follow observed state
A dry-run and a confirmed run SHALL end their output with the `manual` rows, classified after
the run's writes from reads that write nothing, and SHALL omit a row whose target state is
observed. A row whose state `init` cannot read SHALL be printed with `(cannot read: <reason>)`,
and a failed read SHALL NOT change the run's exit code.

#### Scenario: Observed done
- **WHEN** a run meets the secrets `CLAUDE_CODE_OAUTH_TOKEN` and `GRAFANA_SERVICE_ACCOUNT_TOKEN` and the variable `GRAFANA_URL` set, the marketplace at `stable` with auto-update and the plugin installed at user scope, this clone's pre-push hook installed by pre-commit, the default branch requiring both process checks, this clone's settings carrying `env.GH_TOKEN`, the consumer's `.claude/settings.json` carrying `vcs.repository.name=<owner/repo>` among other pairs of `env.OTEL_RESOURCE_ATTRIBUTES`, the repository allowing auto-merge, and a linked private Project with the required workflows enabled and Area options other than the template's
- **THEN** its output carries no `manual` row

#### Scenario: Unreadable state
- **WHEN** the read of the secret names fails, or a machine plugin file is not the JSON shape `init` reads, or the consumer's `.claude/settings.json` is not JSON, its `env` is not an object, or its `env.OTEL_RESOURCE_ATTRIBUTES` is not a string
- **THEN** the run exits as it would otherwise, and the row of that state is printed with `(cannot read: <reason>)`

### Requirement: A Claude session start reports a missing pre-push hook
When the project directory's `.pre-commit-config.yaml` carries the line `# agent-process:begin`
and this clone has `core.hooksPath` set or has no pre-push hook that pre-commit installed, the
installed skill check SHALL exit 0 with a `systemMessage` for the person and an
`additionalContext` for the agent, each naming `agent-process pre-push hook not installed`, the
reason, `git config --unset-all core.hooksPath` where it is set, and
`pre-commit install --hook-type pre-push`. When `core.hooksPath` is set and the hooks directory
git uses holds entries other than `*.sample`, the reason SHALL name them as the `init` row does.
A state it cannot read SHALL print the same marker naming that reason. Without that line, or
with the hook installed, it SHALL add nothing for the hook; a skill marker it prints SHALL stay
in the same output.

#### Scenario: Hook missing
- **WHEN** a Claude session starts in a clone whose `.pre-commit-config.yaml` carries the agent-process block and that has no pre-push hook pre-commit installed, or has `core.hooksPath` set
- **THEN** the check exits 0 and its output names `agent-process pre-push hook not installed`, the reason, and both commands, to the person and to the agent

#### Scenario: Hook missing over existing hooks
- **WHEN** a Claude session starts in a clone whose `.pre-commit-config.yaml` carries the agent-process block and whose `core.hooksPath` directory holds `commit-msg`
- **THEN** the check's output names the directory, `commit-msg`, that git stops running it once `core.hooksPath` is unset, `.pre-commit-config.yaml` and `repo: local`, to the person and to the agent

#### Scenario: Hook installed or not rendered
- **WHEN** the skill is loaded and the clone's `.pre-commit-config.yaml` has no agent-process block, or the clone runs pre-commit's pre-push hook
- **THEN** the check prints nothing and exits 0

#### Scenario: Hook state unreadable
- **WHEN** the check cannot read `.pre-commit-config.yaml`, the git config, or the hook path
- **THEN** the check exits 0 with the `agent-process pre-push hook not installed` marker naming that reason

### Requirement: Init names a failed command's output
When a command `init` runs exits non-zero, the error SHALL name every non-empty captured stream,
stderr before stdout. When neither stream was captured, it SHALL say `output not captured`.

#### Scenario: Output on both streams
- **WHEN** a command exits 1 with text on stderr and different text on stdout
- **THEN** the error names the exit code and both texts, stderr first

#### Scenario: Output not captured
- **WHEN** a command exits 1 and neither of its streams was captured
- **THEN** the error says `output not captured`

### Requirement: The plugin ships the navigation hooks
The plugin SHALL deliver the PreToolUse read-budget policy of the implementation requirement
"Shift-left feedback in Claude" as its own hook for the `Read` tool, running the policy from the
package, so a consumer needs no copy of it, and SHALL ship no navigation hook for the `Bash`
tool. This repository's `.claude/settings.json` SHALL declare no PreToolUse hook for `Bash` or
`Read`.

#### Scenario: Adopted consumer
- **WHEN** the plugin's hook commands run with a project directory that carries `.github/workflows/agent-process.yml` and no copy of the policy, for a whole-file `Read` of a file over the budget
- **THEN** the call is denied and the reason names the range to use instead, and no navigation hook of the plugin matches `Bash`

#### Scenario: Repository settings carry no navigation hook
- **WHEN** the publisher tests read this repository's `.claude/settings.json`
- **THEN** no PreToolUse entry matches `Bash` or `Read`

### Requirement: Plugin hooks act only in adopted repositories
Every tool hook command of the plugin SHALL exit 0 with no output when the session's project
directory has no `.github/workflows/agent-process.yml`. The `SessionStart` environment install
is not gated: `init` and the first propose run of a consumer can share one session.

#### Scenario: Unadopted repository
- **WHEN** any tool hook command of the plugin runs with a project directory that has no `.github/workflows/agent-process.yml`, for an input its policy would deny
- **THEN** it exits 0 with empty stdout

### Requirement: The plugin ships the memory checkpoint
After an `Edit` or `Write` of a file under the agent's auto-memory directory
(`.claude/projects/<project>/memory/`), the plugin's hook SHALL show the agent a reminder
without undoing the write. The reminder SHALL name the file and ask whether every session and
every person working on the repository needs the fact; if so, it SHALL ask the agent to move
the fact into the repository. Any
other path SHALL produce no output. This repository's `.claude/settings.json` SHALL declare no
post-edit hook of its own.

#### Scenario: Memory write in an adopted consumer
- **WHEN** the plugin's `PostToolUse` hook runs with a project directory that carries `.github/workflows/agent-process.yml` and no copy of the check, for a `Write` of a file under `.claude/projects/<project>/memory/` given with either path separator
- **THEN** it exits 2 with stderr naming the file, asking whether every session and every person needs the fact, and if so to move it into the repository

#### Scenario: Write outside auto-memory
- **WHEN** the same hook runs for a file of the repository, including one under `.claude/rules/`, or for a payload without a file path
- **THEN** it exits 0 with no output

#### Scenario: Repository hook carries no memory check
- **WHEN** the publisher tests read this repository's `.claude/settings.json`
- **THEN** it declares no `PostToolUse` hook, so the plugin's checkpoint is the only memory check

### Requirement: The plugin ships edit-time lint
After an `Edit` or `Write`, the plugin's hook SHALL run `pre-commit run --hook-stage pre-commit
--files <edited path>` in the root of the git repository that holds the edited file, a worktree
being its own root, and SHALL show the agent that run's output with exit 2 when the run fails.
A run that passes SHALL produce no output. A file for which git finds no repository, a file inside a git
directory, or a file in a repository without `.github/workflows/agent-process.yml` SHALL
produce no output. When git fails
for the edited file's directory for any other reason, the hook SHALL exit 2 with a marker saying
that edit-time lint is not active and carrying git's error output. When
`pre-commit` is not on `PATH`, the hook SHALL exit 2 with a marker saying that edit-time lint is
not active. This repository's `.pre-commit-config.yaml` SHALL
declare the `ruff-check` and `ruff-format` hooks of `astral-sh/ruff-pre-commit` at the
`pre-commit` stage as its only pin of ruff, and its `.claude/settings.json` SHALL declare no
`PostToolUse` hook.

#### Scenario: Commit-stage finding
- **WHEN** the plugin's hook runs in an adopted consumer whose `.pre-commit-config.yaml` declares a `pre-commit`-stage hook that fails on the edited file
- **THEN** it exits 2 with stderr carrying that hook's output

#### Scenario: Only pre-push hooks declared
- **WHEN** the same hook runs in an adopted consumer whose `.pre-commit-config.yaml` declares hooks only at the `pre-push` stage
- **THEN** it exits 0 with no output, and no `pre-push` hook runs

#### Scenario: Worktree file
- **WHEN** the hook runs with the main checkout of an adopted consumer as its working directory, for a file of a `git worktree` of it, and the consumer's `pre-commit`-stage hook excludes that file's root-relative directory
- **THEN** it exits 0 with no output, and for a file the hook does not exclude it exits 2 with the finding

#### Scenario: Worktree branch config
- **WHEN** the hook runs from the main checkout for a file of a worktree whose branch changed `.pre-commit-config.yaml`
- **THEN** the branch's `pre-commit`-stage hooks run, not the main checkout's

#### Scenario: File outside an adopted repository
- **WHEN** the hook runs from an adopted consumer for a file in no git repository, a file inside a repository's `.git` directory, or a file in a git repository without `.github/workflows/agent-process.yml`
- **THEN** it exits 0 with no output

#### Scenario: Git fails inside a repository
- **WHEN** the hook runs for a file of a git repository that git refuses to read: dubious ownership, an unknown repository extension, or a `.git` file naming a missing git directory
- **THEN** it exits 2 with stderr saying that edit-time lint is not active and carrying git's message

#### Scenario: pre-commit missing
- **WHEN** the hook runs with no `pre-commit` on `PATH`
- **THEN** it exits 2 with stderr naming `pre-commit` and saying that edit-time lint is not active

#### Scenario: This repository's edit-time lint
- **WHEN** the publisher tests read this repository's `.pre-commit-config.yaml`, `.agent-process/requirements-dev.in` and `.claude/settings.json`
- **THEN** the config declares `ruff-check` and `ruff-format` of `astral-sh/ruff-pre-commit` at the `pre-commit` stage only, `requirements-dev.in` names no `ruff`, and the settings declare no `PostToolUse` hook

### Requirement: Init seeds the baseline toolchain
A `.pre-commit-config.yaml` that a run creates SHALL set `minimum_pre_commit_version: "4.4.0"`
and SHALL declare, outside the agent-process block, these hooks. At the `pre-commit` and
`manual` stages: `ruff-check` of `astral-sh/ruff-pre-commit` with the rules `C901`, `PLR0911`,
`PLR0912`, `PLR0913` and `PLR0915` added to its selection, `ruff-format` of the same repository,
`mypy` of `pre-commit/mirrors-mypy` with `args: []`, so an import it cannot resolve fails the
hook, `pylint` of `pylint-dev/pylint` with only `too-many-lines` enabled at 1000 lines, and a
local hook `detect-secrets` that runs detect-secrets in Python UTF-8 mode. At the `manual` stage
only: `pip-audit` of `pypa/pip-audit`, once for `requirements.txt` and once for
`requirements-dev.txt`, each running only while its file is tracked, and a local hook `pytest`
that runs `python -m pytest` of the `python` on `PATH` once, only while a file named
`test_*.py` or `*_test.py` is tracked. Each hook's `rev`, and the `detect-secrets` hook's pinned
dependency, SHALL equal this repository's pin of that tool: ruff the `rev` of this repository's
`.pre-commit-config.yaml`, every other tool its `.agent-process/requirements-dev.txt` line. An
existing `.pre-commit-config.yaml` SHALL keep every byte outside the block.

#### Scenario: Created config
- **WHEN** a confirmed run creates `.pre-commit-config.yaml`
- **THEN** the file declares the agent-process block and those hooks at those stages, and each pin equals this repository's pin of its tool

#### Scenario: Tests run once they exist
- **WHEN** `pre-commit run --hook-stage manual --all-files` runs the created config's `pytest` hook in a repository with no tracked test file, and again after a failing `tests/test_a.py` is tracked
- **THEN** the first run reports the hook skipped and exits 0, and the second runs the test and exits non-zero

#### Scenario: Secret in a file the locale cannot decode
- **WHEN** `pre-commit run --hook-stage manual --all-files` runs the created config's `detect-secrets` entry with `PYTHONUTF8=0`, `PYTHONCOERCECLOCALE=0` and `LC_ALL=C` on a tracked UTF-8 file whose only line is `ключ сервиса: aws_secret_access_key = "<an AWS example key>"`
- **THEN** the run exits non-zero and reports a secret at that file's line 1

#### Scenario: Existing config keeps its hooks
- **WHEN** a confirmed run meets a `.pre-commit-config.yaml` with the agent-process block and hooks of the repository's own
- **THEN** every byte outside the block is unchanged and no baseline hook is added

### Requirement: The plugin installs its runtime environment
At session start, the plugin SHALL install its runtime manifest `.agent-process/requirements.txt`
into a virtual environment under `${CLAUDE_PLUGIN_DATA}` named by the manifest's content, when
no completed environment of that name exists or its interpreter fails `pip check`, and SHALL then export `AGENT_PROCESS_PYTHON`, the
environment's interpreter, through `CLAUDE_ENV_FILE`. An install SHALL NOT modify an environment
of another manifest. Installs under one `${CLAUDE_PLUGIN_DATA}` SHALL run one at a time; an install
that waited for another SHALL reuse the environment the other completed, and an install that
waits longer than 240 seconds SHALL fail. The launcher SHALL run every script with `AGENT_PROCESS_PYTHON` when it is
set, and with `python` otherwise. A failed install, or a hook run without `CLAUDE_PLUGIN_DATA` or
`CLAUDE_ENV_FILE`, SHALL exit 0 with an `agent-process plugin environment not installed` marker
to the person and to the agent; a failed install SHALL be retried at the next session start.

#### Scenario: First session
- **WHEN** the plugin's `SessionStart` hook runs with an empty data directory
- **THEN** it exits 0 with empty stdout, the environment's interpreter exists, and `CLAUDE_ENV_FILE` exports `AGENT_PROCESS_PYTHON` naming it

#### Scenario: Manifest unchanged
- **WHEN** the hook runs again with the same manifest
- **THEN** it does not reinstall the environment and exports `AGENT_PROCESS_PYTHON` again

#### Scenario: Install fails
- **WHEN** the manifest cannot be installed
- **THEN** the hook exits 0, its output names `agent-process plugin environment not installed` to the person and to the agent, and the next run installs again

#### Scenario: Broken environment
- **WHEN** the hook runs and the completed environment's interpreter cannot run
- **THEN** it reinstalls that environment and exports its interpreter

#### Scenario: Hook variables absent
- **WHEN** the hook runs without `CLAUDE_PLUGIN_DATA` or without `CLAUDE_ENV_FILE`
- **THEN** it exits 0 and its output names `agent-process plugin environment not installed` and the missing variable

#### Scenario: Manifest changed
- **WHEN** the hook runs with a manifest different from the one an existing environment was installed from
- **THEN** it installs a second environment, exports that one, and leaves the first unchanged

#### Scenario: Parallel install
- **WHEN** a second install of the same manifest starts while the first is installing
- **THEN** the second runs no install step until the first ends, does not rebuild the environment, and returns the same interpreter

#### Scenario: Install waits too long
- **WHEN** an install has waited 240 seconds for another install to end
- **THEN** it fails with a cause that names the wait, so the hook prints the `agent-process plugin environment not installed` marker

#### Scenario: Launcher uses the session interpreter
- **WHEN** `agent-process <script>` runs with `AGENT_PROCESS_PYTHON` set
- **THEN** the script runs under that interpreter

### Requirement: Bare openspec runs the pin
The plugin SHALL ship `openspec` as an executable of its `bin/`, which SHALL run
`npx -y @fission-ai/openspec@<pin>` with all its arguments and propagate the exit code, where
`<pin>` is the OpenSpec version `init` installs. Outside `openspec/changes/`, no tracked file
other than `bin/openspec` SHALL write an OpenSpec version after `@fission-ai/openspec@`.

#### Scenario: Bare command
- **WHEN** `openspec <args>` runs with the plugin's `bin/` on `PATH` and no other `openspec` before it
- **THEN** `npx` runs with `-y @fission-ai/openspec@<pin> <args>`, each argument intact, and its exit code is the command's

#### Scenario: One pin
- **WHEN** the publisher tests read the tracked files outside `openspec/changes/`
- **THEN** `bin/openspec` names `@fission-ai/openspec@<pin>`, and any other file that writes a version after `@fission-ai/openspec@` fails naming the file

### Requirement: Install's admin steps run as the person
`activate_protection`, the post-merge transitions of `init` and `init`'s reads and writes of a
Project and of the repository's Actions secrets and variables SHALL run each of their `gh` calls without `GH_TOKEN`, `GITHUB_TOKEN` and
`GH_CONFIG_DIR` in its environment, except the `manual agent-board` read, which carries the board
token as its `GH_TOKEN` alone.

#### Scenario: A clone with the agent's identity
- **WHEN** `activate_protection`, or a confirmed run of `init`, runs with `GH_TOKEN` or `GH_CONFIG_DIR` in its environment
- **THEN** every `gh` call of its admin steps and every `gh` call that reads or writes a Project, a secret or a variable runs without `GH_TOKEN`, `GITHUB_TOKEN` and `GH_CONFIG_DIR`, except the `agent-board` read, whose `GH_TOKEN` is the board token

### Requirement: The task-readings caller runs at the release tag
The installer SHALL render a managed `.github/workflows/task-readings.yml` whose one job
`task-readings` runs on a closed pull request that was merged and on a `workflow_dispatch`
with a required number input `pr`, and calls
`ekolvah/agent-process-distribution/.github/workflows/reusable-task-readings.yml@v<version>`
with the PR number as `pr`, the repository variable `GRAFANA_URL` as `grafana_url`, and the
repository secret `GRAFANA_SERVICE_ACCOUNT_TOKEN` as `grafana_service_account_token`. This
repository's `task-readings.yml` SHALL call the same callee at `@main` with the same
triggers, inputs and secret.

#### Scenario: Task-readings caller render
- **WHEN** the installer renders the task-readings caller for release `<version>`
- **THEN** its one job `task-readings` calls `reusable-task-readings.yml@v<version>` on a merged pull request and on a dispatch, with exactly the inputs and secrets the callee declares

### Requirement: An installed repository's sessions carry the goal function
A confirmed installer run SHALL write the managed `.claude/rules/agent-process.md`: the line
`# agent-process:managed`, a blank line, then the installing release's
`skills/agent-process/always-on.md`, which holds the `## Goal function`,
`## Operative principles` and `## Claude harness` sections and no `paths` frontmatter.
`## Operative principles` SHALL state each of §I–VII, and every `§` reference in the file SHALL
name one of them. An existing file without that first line SHALL be a `conflict`.

#### Scenario: Rules file written
- **WHEN** a confirmed run installs into a fresh repository, and again into one that carries another release's rules file
- **THEN** `.claude/rules/agent-process.md` is the marker line, a blank line and the release's `always-on.md`, and that text starts with no `---` frontmatter, holds `## Goal function`, `## Operative principles` and `## Claude harness`, and `## Operative principles` states each of §I–VII, the only principles its `§` references name

#### Scenario: Unmanaged rules file
- **WHEN** a dry-run meets a `.claude/rules/agent-process.md` whose first line is not `# agent-process:managed`
- **THEN** it prints `conflict` for `rules`, exits non-zero, and no consumer file has changed

### Requirement: Task readings are set up, or printed with the reason
When `~/.claude.json` configures the `grafana` MCP server with `GRAFANA_URL` and a token — its
`GRAFANA_SERVICE_ACCOUNT_TOKEN` or the content of its `GRAFANA_SERVICE_ACCOUNT_TOKEN_FILE` — a
run SHALL print the transitions `task-readings-url` (the variable `GRAFANA_URL` set to that
URL), `task-readings-token` (the secret `GRAFANA_SERVICE_ACCOUNT_TOKEN` set to that token) and
`task-readings-dashboard` (the dashboard `agent-process dashboard <owner/repo>` renders, bound
to the stack's datasource of type `yesoreyeram-infinity-datasource`), each `unchanged` when
its state is observed; a confirmed run SHALL perform the planned ones and print the dashboard's
URL. The token SHALL reach `gh` on standard input only and SHALL NOT appear in a command line
or the output. A failed task-readings write SHALL print an error naming its step and exit 1.

A run SHALL plan no task-readings step and send no Grafana request when the repository's
`GRAFANA_URL` names another URL, and no dashboard step when the stack lists no Infinity
datasource or a read of it fails. While the variable, the secret or that dashboard is not set
up and no step sets it up — for another URL, while the secret is missing — the run SHALL print one `manual task-readings` row naming the repository's Actions variables page, the
commands `gh variable set GRAFANA_URL -R <owner/repo>`,
`gh secret set GRAFANA_SERVICE_ACCOUNT_TOKEN -R <owner/repo>` and
`agent-process dashboard <owner/repo>` with the consumer repository substituted, and Grafana's
dashboard import, ending with the reason: `(not found: <what>)`, `(another stack: <URL>)` or
`(cannot read: <reason>)`.

#### Scenario: Setup planned from the MCP config
- **WHEN** a dry-run runs on a repository with neither `GRAFANA_URL` nor `GRAFANA_SERVICE_ACCOUNT_TOKEN`, on a machine whose `grafana` MCP server names a URL and a token, and that stack lists an Infinity datasource
- **THEN** it prints `planned task-readings-url` with that URL, `planned task-readings-token` and `planned task-readings-dashboard` with the datasource's uid, issues no write, prints no `manual task-readings` row, and its output and command lines do not contain the token

#### Scenario: Setup performed
- **WHEN** the same run is confirmed, with the token given inline or as a file
- **THEN** the repository's variable `GRAFANA_URL` holds that URL, its secret `GRAFANA_SERVICE_ACCOUNT_TOKEN` was set from standard input with the token, the stack holds the rendered dashboard with no `${DS_INFINITY}` left and the datasource's uid in its place, the output names the dashboard's URL, and no `manual task-readings` row is printed

#### Scenario: Setup observed
- **WHEN** a run meets the variable `GRAFANA_URL` equal to the config's URL, the secret set, and the rendered dashboard's title present in the stack
- **THEN** all three transitions are `unchanged`, it issues no write, and prints no `manual task-readings` row

#### Scenario: Setup not possible
- **WHEN** the repository's `GRAFANA_URL` names another URL and the secret is missing, or the config's stack lists no Infinity datasource, or its read fails
- **THEN** the run exits as it would otherwise, prints no `task-readings-dashboard` transition (and, for another URL, no task-readings transition, no write and no Grafana request), and the `manual task-readings` row ends with `(another stack: <URL>)`, `(not found: Infinity datasource in <URL>)` or `(cannot read: <reason>)`

#### Scenario: Setup write fails
- **WHEN** a confirmed run's `gh secret set` exits non-zero, or its dashboard import is refused by the stack
- **THEN** it prints an error naming `task-readings-token` or `task-readings-dashboard` with the failure, without the token, and exits 1

#### Scenario: Another stack already set
- **WHEN** the repository's `GRAFANA_URL` names another URL and its secret `GRAFANA_SERVICE_ACCOUNT_TOKEN` is set
- **THEN** the run prints no task-readings transition and no `manual task-readings` row

### Requirement: Install reports a pending agent identity
`init` SHALL print a `manual agent-identity` row unless the App that `agent-process.app-id`
names, authenticated with `~/.claude/agent-process-app.pem`, reads its installation on the
repository with write access to contents, issues, pull requests, workflows and actions and
without `administration: write`, whatever the session's environment. The row SHALL name the
reason and the fix the session-start hook's marker names.

#### Scenario: Identity pending
- **WHEN** a run meets a clone where `agent-process.app-id` is unset, the key is missing or cannot sign a JWT the API accepts, the App is not installed on the repository, or its installation lacks write access to one of contents, issues, pull requests, workflows and actions, or has `administration: write`
- **THEN** its output carries one `manual agent-identity` row naming that reason and the fix

#### Scenario: Identity holds
- **WHEN** a run meets a clone where the App named by `agent-process.app-id` is installed on the repository with write access to contents, issues, pull requests, workflows and actions, without `administration: write`, and the key signs for it
- **THEN** its output carries no `manual agent-identity` row

### Requirement: A Claude session start reports release drift
When the project's `openspec/config.yaml` holds the line `# agent-process:begin`, the plugin's
`SessionStart` hook SHALL compare the recorded release with its own as `start_change` does and,
on drift, exit 0 with a `systemMessage` for the person and an `additionalContext` for the agent,
each naming `agent-process release drift`, both releases and the fix for that direction, which
for a recorded release that is absent, unparsable or older is `/agent-process:init`. A config it
cannot read SHALL print the same marker naming that reason. Without that line or that file, or
with equal releases, it SHALL add nothing for the release.

#### Scenario: Repository behind the plugin
- **WHEN** a Claude session starts in a project whose config block records `3.29.0` and the plugin is a later release
- **THEN** the hook exits 0 and its output names `agent-process release drift`, both releases and `/agent-process:init`, to the person and to the agent

#### Scenario: Release current or not installed
- **WHEN** the config block records the plugin's release, or the config holds no agent-process block, or there is no config
- **THEN** the hook adds nothing for the release

#### Scenario: Release undecidable
- **WHEN** the project's `openspec/config.yaml` cannot be read
- **THEN** the hook exits 0 and its output names `agent-process release drift` and `cannot check`

### Requirement: Install continues past the installation PR
The Install procedure of the shared skill SHALL, after the confirmed run opens the installation
PR, run `agent-process wait_for_pr <PR>`. On a first exit 3 it SHALL rerun once; a failing
`agent-process / quality` it SHALL fix by a commit on the PR and run it again; review threads and
any other failure, a second exit 3 included, it SHALL show the person, proposing a P0/P1 thread on
an installer-managed file as an issue in `ekolvah/agent-process-distribution`. Once the checks are
green it SHALL ask the person to merge; then, or on exit 4, it SHALL read
`gh pr view <PR> --json state`. On `MERGED` it SHALL, in the same session and without asking,
run step 5: `init --confirm` with the same arguments, then `gh auth setup-git`, then, when that
run printed a `manual agent-identity` or `manual agent-board` row, show the person the row's fix
and ask them to restart Claude Code after it; the merge is the consent. On any other state it
SHALL show the person the state and stop install.

#### Scenario: Installation PR merged
- **WHEN** the agent follows the skill's Install procedure and the installation PR it opened is merged
- **THEN** it runs `init --confirm` again without a new question, then `gh auth setup-git`, and asks the person at most to do a row's fix and restart Claude Code

#### Scenario: Unasked upgrade PR merged
- **WHEN** the PR of a confirm run without asking is merged
- **THEN** the agent runs step 5, whose `init --confirm` prints each post-merge transition `unchanged`, and asks the person nothing

### Requirement: Init replaces the template's areas
`init` SHALL take a repeatable `--area <name>`; an empty name, a name holding `"`, or a repeated
name SHALL exit 2 before any command. With `--area`, a `project-areas` transition SHALL be
`planned` while the linked Project — or the copy the run makes — has the template's `Area`
options and no view named after a given area other than an area view, and `unchanged`
otherwise; an area view is named after a template option or carries no filter or the filter
below. The copy's views are read only at the write, where such a view SHALL fail the step
before any write. A confirmed run SHALL give each given name one view of that name with the
filter `-status:Done area:"<name>"`, SHALL delete the other views named after a template
option, and SHALL then set the `Area` options to exactly the given names; other views SHALL be
unchanged.

#### Scenario: Copy gets the consumer's areas
- **WHEN** a confirmed run with `--area Alpha --area "Beta Two"` copies and links the template Project
- **THEN** the linked Project's `Area` options are exactly `Alpha`, `Beta Two`, its views are the template's `Open`, `Bugs`, `Empty` and `Alpha`, `Beta Two` with their filters, and its output carries no `manual project-areas` row

#### Scenario: Retry completes the views
- **WHEN** a confirmed run with `--area Alpha` meets a Project with the template's options, a view `Alpha` with no filter and the template's `Distribution` view
- **THEN** the transition is `planned`, and the run ends with one view `Alpha` with its filter and no `Distribution` view

#### Scenario: Areas not replaced
- **WHEN** a run with `--area Alpha` meets a linked Project whose options differ from the template's, that is the template, that has no `Area` field, or that has a view `Alpha` with another filter
- **THEN** the transition is `unchanged` and the run issues no Project write

#### Scenario: Copy keeps its other views
- **WHEN** a confirmed run with `--area Bugs` copies and links the template Project
- **THEN** the run exits 1 naming `Bugs`, and the copy keeps the template's options and views

#### Scenario: Invalid area
- **WHEN** `--area` is given an empty name, a name holding `"`, or the same name twice
- **THEN** the run exits 2 and issues no command

### Requirement: An upgrade's PR approval is its consent
The Install procedure of the shared skill SHALL, after showing a dry-run that exits 0, run
`--confirm` without asking: starting install is the consent to the run's writes outside the
PR, and the person's merge of the PR is the consent to its changes and to the post-merge run.
When that dry-run prints `approval-ruleset` and `auto-merge` `unchanged`, it SHALL then run `gh pr merge <PR> --auto --squash` on the PR the run opened and ask the person to
approve it. A dry-run that exits non-zero it SHALL show the person and SHALL NOT confirm.

#### Scenario: Upgrade with the agent's identity
- **WHEN** the dry-run exits 0 and prints `approval-ruleset` and `auto-merge` `unchanged`
- **THEN** the agent runs `--confirm` unasked, runs `gh pr merge <PR> --auto --squash` on the PR it opened, and asks the person to approve it

#### Scenario: Write outside the PR or no agent identity
- **WHEN** the dry-run exits 0 and plans a `project-copy`, `project-link`, `pre-push`, `project-areas` or `task-readings-*` transition, prints `approval-ruleset` or `auto-merge` other than `unchanged`, or prints a `manual agent-identity` row
- **THEN** the agent runs `--confirm` without asking and asks the person only to merge the PR it opened

#### Scenario: Dry-run conflict
- **WHEN** the dry-run exits non-zero
- **THEN** the agent shows its output to the person and does not run `--confirm`

### Requirement: Init writes the telemetry attribution
`init` SHALL set `env.OTEL_RESOURCE_ATTRIBUTES` of the consumer's `.claude/settings.json` to
`vcs.repository.name=<owner/repo>,vcs.repository.url.full=https://github.com/<owner/repo>`,
with the consumer repository substituted, when that file is absent, or is in the form `init`
writes and sets no such variable, and neither `init`'s environment nor `env` of
`~/.claude/settings.json` sets that variable. Otherwise, while the file's value, read as comma-joined
`key=value` pairs, carries no pair `vcs.repository.name=<owner/repo>`, a run SHALL print, as
`manual telemetry-attribution`, that value, that the settings value replaces the machine's
value of that variable, and the reason `init` did not write it.

#### Scenario: Attribution written
- **WHEN** a dry-run and then a confirmed run complete on a consumer whose `.claude/settings.json` sets no `env.OTEL_RESOURCE_ATTRIBUTES`, on a machine that sets none
- **THEN** the dry-run leaves the file unchanged, the confirmed run leaves it carrying the value of that repository, and neither prints a `manual telemetry-attribution` row

#### Scenario: Machine attribution kept
- **WHEN** a confirmed run completes on such a consumer while `init`'s environment sets `OTEL_RESOURCE_ATTRIBUTES=team=media`
- **THEN** the file carries no `env.OTEL_RESOURCE_ATTRIBUTES` after the run, and its output carries one `manual telemetry-attribution` row naming the value of that repository, `replaces` and `team=media`

#### Scenario: Another repository's attribution
- **WHEN** a run completes on a consumer whose `env.OTEL_RESOURCE_ATTRIBUTES` carries `vcs.repository.name` of another repository
- **THEN** the file's value is unchanged, and its output carries the `manual telemetry-attribution` row

#### Scenario: Settings in another form
- **WHEN** a run completes on a consumer whose `.claude/settings.json` needs no other change from `init` and is not in the form `init` writes
- **THEN** its `settings` step is unchanged, and its output carries the `manual telemetry-attribution` row naming that form as the reason

### Requirement: Init runs the post-merge steps
A run SHALL read the PR whose head is the installation branch of its release, and, once that PR
reads `MERGED`, SHALL classify these transitions after the onboarding steps and a confirmed run
SHALL write them in this order: `protection`, `unchanged` when the default branch's rules
require both process checks, otherwise the ruleset *Protection activation observes quality
first* allows from that PR's head, and `conflict` naming the observation where it refuses;
and, when the App's installation on the repository reads, `agent-variable`, the repository
variable `AGENT_BOT` set to the installation's `app_slug`, `unchanged` when it reads that slug;
`approval-ruleset`, the shipped approval ruleset, converged as the process ruleset is;
`auto-merge`, `unchanged` when the repository's `allow_auto_merge` is true; and `merge-app`, the
repository variable `AGENT_APP_CLIENT_ID` set to the `client_id` that `GET /app` reads with the
App's JWT, the environment `auto-merge` with the default branch as its only deployment branch,
and that environment's secret `AGENT_APP_KEY` set to the App's private key on standard input,
`unchanged` when the variable reads that client id, the environment allows only the default
branch, and its secret names include `AGENT_APP_KEY`. After a ruleset write
the run SHALL read the ruleset back and exit non-zero unless it is the one planned: `protection`
as `activate_protection` reads it back, `approval-ruleset` by planning it again as `unchanged`.
Before that PR reads `MERGED`, each `planned` transition SHALL print `after-merge` and SHALL NOT
be written, a `conflict` staying one, and the body of the installation PR SHALL list them as
what its merge authorizes: the confirmed run that opens the PR writes them into it, and a
confirmed run that meets the PR open with another list rewrites its body with `gh pr edit
--body`. No line a run prints and no command line it issues SHALL carry the private key.

#### Scenario: Before the merge
- **WHEN** a confirmed run with the App's installation readable opens the installation PR, in a repository with none of these states done
- **THEN** it prints `after-merge` for the five transitions, the PR's body lists them, and it issues none of their writes; a later confirmed run that meets the PR open with a changed list rewrites the body to it

#### Scenario: Upgrade with the steps done
- **WHEN** a dry-run meets an open upgrade PR in a repository whose post-merge states are all done
- **THEN** it prints each post-merge transition `unchanged` and no `after-merge` line

#### Scenario: After the merge
- **WHEN** a confirmed run with the App's installation readable meets the merged installation PR whose head has both process checks green
- **THEN** it writes the five transitions in order, `AGENT_BOT` reads the App's slug, `AGENT_APP_CLIENT_ID` the App's client id, the environment `auto-merge` deploys only from the default branch and its `AGENT_APP_KEY` holds the private key with no output line or command line carrying it, and a rerun prints each `unchanged`

#### Scenario: Quality not observed
- **WHEN** a confirmed run meets the merged installation PR whose head has no successful `agent-review / agent-review` run
- **THEN** it prints `conflict protection` naming that observation, exits non-zero, and issues no post-merge write

### Requirement: A Claude session start takes the agent's token
In a project directory that carries `.github/workflows/agent-process.yml`, the plugin's
session-start hook SHALL, when the conditions of `manual agent-identity` hold, mint an
installation token for the project's repository, log it in as the only `github.com` account of
a `gh` configuration directory of the session, and append to `CLAUDE_ENV_FILE` the export of
that directory as `GH_CONFIG_DIR` and the removal of `GH_TOKEN` and `GITHUB_TOKEN`. Otherwise it
SHALL export nothing, exit 0, and add to its `systemMessage` and `additionalContext`
`agent-process agent identity not set`, the reason, and the fix: the App steps of Install's
Prepare in the agent-process skill, then the restart of Claude Code. In a project directory
without that workflow it SHALL do neither, whatever `openspec/config.yaml` holds.

#### Scenario: Token taken
- **WHEN** a session starts in a project that carries the workflow, and the conditions of `manual agent-identity` holding
- **THEN** the env file exports `GH_CONFIG_DIR` as a directory whose `gh` account holds the minted token and unsets `GH_TOKEN` and `GITHUB_TOKEN`, and the hook's output does not name `agent-process agent identity not set`

#### Scenario: Identity missing
- **WHEN** a session starts in a project that carries the workflow, and a condition of `manual agent-identity` fails or the mint fails
- **THEN** the env file exports nothing, the hook exits 0, and its output names `agent-process agent identity not set`, the reason and the fix

#### Scenario: Project without the block
- **WHEN** a session starts in a project without the workflow whose `openspec/config.yaml` lacks the block
- **THEN** the env file exports nothing and the output does not name `agent-process agent identity not set`

#### Scenario: Unadopted project
- **WHEN** a session starts in a project without the workflow whose `openspec/config.yaml` holds the agent-process block
- **THEN** the env file exports nothing and the output does not name `agent-process agent identity not set`

### Requirement: The skill check passes the seeded format
The skill check `.claude/agent-process-check.py` that a run installs SHALL be left unchanged by
the seeded `ruff-format` hook whatever the consumer's ruff configuration.

#### Scenario: Any consumer ruff configuration
- **WHEN** the seeded `ruff-format` hook runs at the seeded pin on the installed skill check, with no ruff configuration or with another `line-length`
- **THEN** it passes and the file is unchanged

### Requirement: The App opens the installation PR
No `gh` call of the onboarding steps SHALL inherit the session's identity. A confirmed run
SHALL create and edit the onboarding issue and the installation PR as the App: without
`GH_TOKEN` and `GITHUB_TOKEN`, with `GH_CONFIG_DIR` a directory of the run whose only
`github.com` account holds an installation token narrowed to the repository, removed before the
run exits. Every other `gh` call of the onboarding steps SHALL run without `GH_TOKEN`,
`GITHUB_TOKEN` and `GH_CONFIG_DIR`. When a condition of `manual agent-identity` fails, the
`onboarding-pr` step SHALL be `conflict` naming that condition and Install's Prepare. No output
line SHALL carry the token.

#### Scenario: Upgrade from another session
- **WHEN** a confirmed run opens the installation PR with the App's installation readable and no `GH_CONFIG_DIR` in its environment
- **THEN** `gh issue create` and `gh pr create` run with a `GH_CONFIG_DIR` holding the minted token and without `GH_TOKEN` and `GITHUB_TOKEN`, the onboarding reads run without the three variables, the directory is gone after the run, and no output line carries the token

#### Scenario: Onboarding without the App
- **WHEN** a dry-run or a confirmed run reaches `onboarding-pr` while a condition of `manual agent-identity` fails
- **THEN** it prints `conflict onboarding-pr` naming that condition and Install's Prepare, exits non-zero, mints no token and makes no write

### Requirement: Skill scripts verify TLS to a trusted intermediate
Every HTTPS request a skill script sends through `urllib` SHALL pass a context from
`ssl.create_default_context()` with `ssl.VERIFY_X509_PARTIAL_CHAIN` added to its
`verify_flags`. The context SHALL keep certificate and hostname verification.

#### Scenario: GitHub API request
- **WHEN** `app_token` sends a request to the GitHub API
- **THEN** the context passed to `urlopen` requires a certificate, checks the hostname, and has `VERIFY_X509_PARTIAL_CHAIN` set

#### Scenario: Grafana API request
- **WHEN** `readings_setup`'s client sends a request to the Grafana API
- **THEN** the context passed to `urlopen` requires a certificate, checks the hostname, and has `VERIFY_X509_PARTIAL_CHAIN` set

### Requirement: A Claude session refreshes the agent's token
In a session whose start exported the agent's `GH_CONFIG_DIR`, the plugin's `PreToolUse` hook on
`Bash` SHALL mint a new installation token into that directory before the call when less than 35
minutes of the stored one remain, and SHALL NOT block the call: on a failed mint it SHALL exit 0
and add to its `systemMessage` and `additionalContext` `agent-process agent token not refreshed`
and the reason.

#### Scenario: Token near expiry
- **WHEN** a `Bash` call starts in such a session with less than 35 minutes of the stored token left
- **THEN** the directory's `gh` account holds a newly minted token before the call runs

#### Scenario: Token fresh
- **WHEN** a `Bash` call starts in such a session with 35 minutes or more of the stored token left
- **THEN** the hook sends no request to GitHub and the call runs

#### Scenario: Session ends
- **WHEN** a session that exported the agent's `GH_CONFIG_DIR` ends, or another session starts
- **THEN** the ending session's directory is removed, and a start removes no directory whose stored `refresh-after` passed less than seven days ago

#### Scenario: Refresh fails
- **WHEN** the mint fails
- **THEN** the hook exits 0, the call runs, and the output names `agent-process agent token not refreshed` and the reason

### Requirement: Install reports a missing board token
`init` SHALL print a `manual agent-board` row when `~/.claude/agent-process-board-token` is
missing or blank, or the repository's linked Project, read with it, reports `viewerCanUpdate`
false or refuses `set_status`'s `gh project field-list` call; while no Project is linked it SHALL
check the file alone. The row SHALL name the reason and the fix, the board-token step of Install's Prepare.

#### Scenario: Board token missing
- **WHEN** a run meets a machine without the file, or with a token that cannot update the linked Project or lacks `read:org` or `read:discussion`
- **THEN** its output carries one `manual agent-board` row naming the reason and the fix

#### Scenario: Board token before a Project
- **WHEN** a dry-run meets a repository with no linked Project and a non-blank file
- **THEN** its output carries no `manual agent-board` row and the run sends no request with the board token

#### Scenario: Board token holds
- **WHEN** the file's token reads the linked Project's `viewerCanUpdate` true and its fields through `gh project field-list`
- **THEN** its output carries no `manual agent-board` row

### Requirement: The agent's credentials stay out of output
No output of the session-start hook, the token refresh or `init` SHALL carry the App's key, an
installation token or the board token.

#### Scenario: Credentials in play
- **WHEN** any of them runs with the key, a minted token and the board token in use, on success or on failure
- **THEN** none of its output lines carries the key, the installation token or the board token

### Requirement: Every PR enables its auto-merge
The installer SHALL render a managed `.github/workflows/auto-merge.yml`, and this repository
SHALL carry the same file. Its one job `auto-merge` SHALL run on `pull_request_target` of types
`opened`, `reopened` and `ready_for_review`, only for a PR that is not a draft and whose head
repository is the repository itself, SHALL run in the environment `auto-merge`, SHALL check out
no code, SHALL mint the App's installation token with `actions/create-github-app-token` from the
repository variable `AGENT_APP_CLIENT_ID` as `client-id` and the environment secret
`AGENT_APP_KEY`, and SHALL run `gh pr merge <PR> --auto --squash` under that token. While
`AGENT_APP_CLIENT_ID` or `AGENT_APP_KEY` is empty the job SHALL issue no `gh pr merge`, SHALL emit
a warning annotation naming both, and SHALL succeed.

#### Scenario: Auto-merge workflow render
- **WHEN** the installer renders the auto-merge workflow
- **THEN** its file equals this repository's `.github/workflows/auto-merge.yml`, its one job runs on `pull_request_target` of `opened`, `reopened` and `ready_for_review`, is skipped for a draft or a fork head, runs in the environment `auto-merge`, has no checkout step, mints the token with `client-id` from `vars.AGENT_APP_CLIENT_ID` and `private-key` from `secrets.AGENT_APP_KEY`, and runs `gh pr merge` with `--auto --squash` under the minted token

#### Scenario: App key missing
- **WHEN** the job runs while `AGENT_APP_CLIENT_ID` or `AGENT_APP_KEY` is empty
- **THEN** it mints no token, issues no `gh pr merge`, emits a warning naming `AGENT_APP_CLIENT_ID` and `AGENT_APP_KEY`, and succeeds
