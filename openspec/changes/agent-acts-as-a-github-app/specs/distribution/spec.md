## MODIFIED Requirements

### Requirement: Install's admin steps run as the person
`activate_protection`, the post-merge transitions of `init` and `init`'s reads and writes of a
Project and of the repository's Actions secrets and variables SHALL run each of their `gh` calls without `GH_TOKEN`, `GITHUB_TOKEN` and
`GH_CONFIG_DIR` in its environment, except the `manual agent-board` read, which carries the board
token as its `GH_TOKEN` alone.

#### Scenario: A clone with the agent's identity
- **WHEN** `activate_protection`, or a confirmed run of `init`, runs with `GH_TOKEN` or `GH_CONFIG_DIR` in its environment
- **THEN** every `gh` call of its admin steps and every `gh` call that reads or writes a Project, a secret or a variable runs without `GH_TOKEN`, `GITHUB_TOKEN` and `GH_CONFIG_DIR`, except the `agent-board` read, whose `GH_TOKEN` is the board token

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

### Requirement: A Claude session start takes the agent's token
In a project whose `openspec/config.yaml` holds the agent-process block, the plugin's
session-start hook SHALL, when the conditions of `manual agent-identity` hold, mint an
installation token for the project's repository, log it in as the only `github.com` account of
a `gh` configuration directory of the session, and append to `CLAUDE_ENV_FILE` the export of
that directory as `GH_CONFIG_DIR` and the removal of `GH_TOKEN` and `GITHUB_TOKEN`. Otherwise it
SHALL export nothing, exit 0, and add to its `systemMessage` and `additionalContext`
`agent-process agent identity not set`, the reason, and the fix: the App steps of Install's
Prepare in the agent-process skill, then the restart of Claude Code. In a project without the
block it SHALL do neither.

#### Scenario: Token taken
- **WHEN** a session starts in a project with the block, and the conditions of `manual agent-identity` holding
- **THEN** the env file exports `GH_CONFIG_DIR` as a directory whose `gh` account holds the minted token and unsets `GH_TOKEN` and `GITHUB_TOKEN`, and the hook's output does not name `agent-process agent identity not set`

#### Scenario: Identity missing
- **WHEN** a session starts in a project with the block, and a condition of `manual agent-identity` fails or the mint fails
- **THEN** the env file exports nothing, the hook exits 0, and its output names `agent-process agent identity not set`, the reason and the fix

#### Scenario: Project without the block
- **WHEN** a session starts in a project whose `openspec/config.yaml` lacks the block
- **THEN** the env file exports nothing and the output does not name `agent-process agent identity not set`

### Requirement: Init runs the post-merge steps
A run SHALL read the PR whose head is the installation branch of its release, and, once that PR
reads `MERGED`, SHALL classify these transitions after the onboarding steps and a confirmed run
SHALL write them in this order: `protection`, `unchanged` when the default branch's rules
require both process checks, otherwise the ruleset *Protection activation observes quality
first* allows from that PR's head, and `conflict` naming the observation where it refuses;
and, when the App's installation on the repository reads, `agent-variable`, the repository
variable `AGENT_BOT` set to the installation's `app_slug`, `unchanged` when it reads that slug;
`approval-ruleset`, the shipped approval ruleset, converged as the process ruleset is; and
`auto-merge`, `unchanged` when the repository's `allow_auto_merge` is true. After a ruleset write
the run SHALL read the ruleset back and exit non-zero unless it is the one planned: `protection`
as `activate_protection` reads it back, `approval-ruleset` by planning it again as `unchanged`.
Before that PR reads `MERGED`, each `planned` transition SHALL print `after-merge` and SHALL NOT
be written, a `conflict` staying one, and the body of the installation PR SHALL list them as
what its merge authorizes: the confirmed run that opens the PR writes them into it, and a
confirmed run that meets the PR open with another list rewrites its body with `gh pr edit
--body`.

#### Scenario: Before the merge
- **WHEN** a confirmed run with the App's installation readable opens the installation PR, in a repository with none of these states done
- **THEN** it prints `after-merge` for the four transitions, the PR's body lists them, and it issues none of their writes; a later confirmed run that meets the PR open with a changed list rewrites the body to it

#### Scenario: Upgrade with the steps done
- **WHEN** a dry-run meets an open upgrade PR in a repository whose post-merge states are all done
- **THEN** it prints each post-merge transition `unchanged` and no `after-merge` line

#### Scenario: After the merge
- **WHEN** a confirmed run with the App's installation readable meets the merged installation PR whose head has both process checks green
- **THEN** it writes the four transitions in order, `AGENT_BOT` reads the App's slug, and a rerun prints each `unchanged`

#### Scenario: Quality not observed
- **WHEN** a confirmed run meets the merged installation PR whose head has no successful `agent-review / agent-review` run
- **THEN** it prints `conflict protection` naming that observation, exits non-zero, and issues no post-merge write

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

## ADDED Requirements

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

## REMOVED Requirements

### Requirement: Init finds the agent account
**Reason**: The agent is the GitHub App that `agent-process.app-id` names; no second `gh` account
exists to find.
**Migration**: Remove the machine user from the repository's collaborators, run
`gh auth logout --user <bot>` and `git config --global --unset agent-process.bot`; drop `--agent`
from `init` calls.

### Requirement: Install's identity step asks nothing
**Reason**: The App's creation, installation and key, and the board token, are the person's
steps in a browser; no command remains for the agent to run on their behalf.
**Migration**: Install shows the fix of a `manual agent-identity` or `manual agent-board` row
after the merge instead.
