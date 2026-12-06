## MODIFIED Requirements

### Requirement: Init runs the post-merge steps
A run SHALL read the PR whose head is the installation branch of its release, and, once that PR
reads `MERGED`, SHALL classify these transitions after the onboarding steps and a confirmed run
SHALL write them in this order: `protection`, `unchanged` when the default branch's rules
require both process checks, otherwise the ruleset *Protection activation observes quality
first* allows from that PR's head, and `conflict` naming the observation where it refuses;
and, with an agent account, `agent-collaborator`, the `push` invitation of the agent and its
acceptance with the agent's token, `unchanged` when that token's permission on the repository
is write or maintain; `agent-project`, the `WRITER` role of the agent on the linked Project,
`unchanged` when that token reads the Project's `viewerCanUpdate` true; `agent-variable`, the
repository variable `AGENT_BOT` set to the agent's login, `unchanged` when it reads that login;
`approval-ruleset`, the shipped approval ruleset, converged as the process ruleset is; and
`auto-merge`, `unchanged` when the repository's `allow_auto_merge` is true. After a ruleset write
the run SHALL read the ruleset back and exit non-zero unless it is the one planned: `protection`
as `activate_protection` reads it back, `approval-ruleset` by planning it again as `unchanged`.
Before that PR reads `MERGED`, each `planned` transition SHALL print `after-merge` and SHALL NOT
be written, a `conflict` staying one, and the body of the installation PR SHALL list them as
what its merge authorizes: the confirmed run that opens the PR writes them into it, and a
confirmed run that meets the PR open with another list rewrites its body with `gh pr edit
--body`. No line a run prints SHALL carry the agent's token.

#### Scenario: Before the merge
- **WHEN** a confirmed run with an agent account opens the installation PR, in a repository with none of these states done
- **THEN** it prints `after-merge` for the six transitions, the PR's body lists them, and it issues none of their writes; a later confirmed run that meets the PR open with a changed list rewrites the body to it

#### Scenario: Upgrade with the steps done
- **WHEN** a dry-run meets an open upgrade PR in a repository whose post-merge states are all done
- **THEN** it prints each post-merge transition `unchanged` and no `after-merge` line

#### Scenario: After the merge
- **WHEN** a confirmed run with an agent account meets the merged installation PR whose head has both process checks green
- **THEN** it writes the six transitions in order, `AGENT_BOT` reads the agent's login, no output line carries the agent's token, and a rerun prints each `unchanged`

#### Scenario: Quality not observed
- **WHEN** a confirmed run meets the merged installation PR whose head has no successful `agent-review / agent-review` run
- **THEN** it prints `conflict protection` naming that observation, exits non-zero, and issues no post-merge write
