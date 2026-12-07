## ADDED Requirements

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
