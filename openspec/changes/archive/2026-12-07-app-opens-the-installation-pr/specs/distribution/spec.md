## ADDED Requirements

### Requirement: The App opens the installation PR
No `gh` call of the onboarding steps SHALL inherit the session's identity. When the App's
installation on the repository reads (the conditions of `manual agent-identity`), a confirmed
run SHALL create the onboarding issue and the installation PR as the App: without `GH_TOKEN`
and `GITHUB_TOKEN`, with `GH_CONFIG_DIR` a directory of the run whose only `github.com` account
holds an installation token narrowed to the repository, removed before the run exits. Every
other `gh` call of the onboarding steps, and those two when the installation does not read, SHALL run
without `GH_TOKEN`, `GITHUB_TOKEN` and `GH_CONFIG_DIR`. When the installation does not read and
the ruleset `agent-process person approves` exists on the repository, or the rulesets cannot be
read, a planned `onboarding-pr` SHALL be `conflict` naming the reason and the App install of
Install's Prepare. No output line SHALL carry the token.

#### Scenario: Upgrade from another session
- **WHEN** a confirmed run opens the installation PR with the App's installation readable and no `GH_CONFIG_DIR` in its environment
- **THEN** `gh issue create` and `gh pr create` run with a `GH_CONFIG_DIR` holding the minted token and without `GH_TOKEN` and `GITHUB_TOKEN`, the onboarding reads run without the three variables, the directory is gone after the run, and no output line carries the token

#### Scenario: First install without the App
- **WHEN** a confirmed run opens the installation PR with no App installed and no approval ruleset
- **THEN** `gh issue create` and `gh pr create` run without `GH_TOKEN`, `GITHUB_TOKEN` and `GH_CONFIG_DIR`, and no token is minted

#### Scenario: Approval ruleset without the App
- **WHEN** a run plans `onboarding-pr` with the App not installed and the ruleset `agent-process person approves` present, or the rulesets unreadable
- **THEN** it prints `conflict onboarding-pr` naming that reason and the App install, exits non-zero, and makes no write
