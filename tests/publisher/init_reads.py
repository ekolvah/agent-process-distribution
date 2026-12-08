"""The readings of an `init` run the installer tests share: the git state, the kind of each
`gh` command the runner logged, the pushes and the `manual` rows."""

from __future__ import annotations

import json
from pathlib import Path

from tests.publisher.app_fakes import CLIENT_ID, KEY_TEXT, SLUG
from tests.publisher.init_harness import OWNER, REPO_NAME, ROOT, Runner, Sandbox, git

# The plan labels and managed files of a consumer installation.
LABELS = [
    "onboarding-branch",
    "openspec",
    "config",
    "workflow",
    "review",
    "task-readings",
    "auto-merge-workflow",
    "dependabot",
    "quality",
    "pre-commit",
    "settings",
    "check",
    "rules",
    "project-copy",
    "project-link",
    "onboarding-commit",
    "onboarding-issue",
    "onboarding-push",
    "onboarding-pr",
    "pre-push",
]
CONSUMER_FILES = {
    ".github/workflows/agent-process.yml",
    ".github/workflows/agent-review.yml",
    ".github/workflows/task-readings.yml",
    ".github/workflows/auto-merge.yml",
    ".github/dependabot.yml",
    ".pre-commit-config.yaml",
    ".github/agent-process-quality.json",
    ".claude/settings.json",
    ".claude/agent-process-check.py",
    ".claude/rules/agent-process.md",
}


def _refs(path: Path) -> str:
    return git("for-each-ref", "--format=%(refname) %(objectname)", cwd=path)


def _git_state(sb: Sandbox) -> tuple[str, str, str]:
    """The consumer's refs and HEAD, and `origin`'s refs. HEAD is read as written, so that an
    unborn one is a state too."""
    head = (sb.root / ".git" / "HEAD").read_text(encoding="utf-8")
    return _refs(sb.root), head, _refs(sb.origin)


# The post-merge steps of a run before the merge, the App installed (the sandbox's default).
AFTER_MERGE = dict.fromkeys(
    ("protection", "agent-variable", "approval-ruleset", "auto-merge", "merge-app"),
    "after-merge",
)

AREA_WRITES = (
    "updateProjectV2Field(",
    "createProjectV2View(",
    "updateProjectV2View(",
    "deleteProjectV2View(",
)


POST_MERGE_WRITES = {
    "rulesets": "ruleset",
    "environments": "environment",
}


def _post_merge_write(args: list[str]) -> str | None:
    if args[0] == "api" and "-X" in args:
        endpoint = args[args.index("-X") + 2]
        (kind,) = [kind for part, kind in POST_MERGE_WRITES.items() if part in endpoint]
        return kind
    return None


def _gh_kind(args: list[str]) -> str:
    """`read`, `copy`, `link`, `issue`, `pr`, `areas`, `login` (the App's token minted for the
    onboarding writes), or a post-merge write: `ruleset`, `variable`, `auto-merge`,
    `environment`, `pr-edit`, `secret`;
    any other
    `gh` command fails the test."""
    reads = (
        ["repo", "view"],
        ["issue", "list"],
        ["pr", "list"],
        ["pr", "view"],
        ["secret", "list"],
        ["variable", "list"],
        ["project", "field-list"],
    )
    if args[:2] in reads:
        return "read"
    if args[0] == "api" and args[1] != "graphql" and "-X" not in args:
        assert args[-1].startswith((f"repos/{OWNER}/{REPO_NAME}", "user/")), args
        return "read"
    written = _post_merge_write(args)
    if written:
        return written
    if args[:2] == ["api", "graphql"] and not any("mutation" in part for part in args):
        return "read"
    kinds = {
        ("project", "copy"): "copy",
        ("project", "link"): "link",
        ("issue", "create"): "issue",
        ("pr", "create"): "pr",
        ("pr", "edit"): "pr-edit",
        ("auth", "login"): "login",
        ("repo", "edit"): "auto-merge",
        ("variable", "set"): "variable",
        ("secret", "set"): "secret",
    }
    if tuple(args[:2]) in kinds:
        return kinds[args[0], args[1]]
    if args[:2] == ["api", "graphql"] and any(write in args[3] for write in AREA_WRITES):
        return "areas"
    raise AssertionError(f"gh command that is not a read or an allowed write: {args}")


def _pushes(runner: Runner) -> list[list[str]]:
    return [cmd for cmd in runner.log if Path(cmd[0]).stem.lower() == "git" and "push" in cmd]


PROCESS_CHECKS = ("agent-process / quality", "agent-review / agent-review")
TEMPLATES = ROOT / "skills" / "agent-process" / "templates"
# The deployment branch policy of an environment that admits only its named branches.
CUSTOM_BRANCHES = {"protected_branches": False, "custom_branch_policies": True}
APPROVAL = json.loads((TEMPLATES / "approval_ruleset.json").read_text(encoding="utf-8"))


def _done_states(sb: Sandbox) -> None:
    """Every post-merge state as the post-merge run leaves it."""
    sb.github.required_checks = list(PROCESS_CHECKS)
    sb.github.variables["AGENT_BOT"] = SLUG
    sb.github.rulesets[1000] = {**APPROVAL, "id": 1000, "source_type": "Repository"}
    sb.github.allow_auto_merge = True
    sb.github.variables["AGENT_APP_CLIENT_ID"] = CLIENT_ID
    sb.github.environments["auto-merge"] = {
        "policy": dict(CUSTOM_BRANCHES),
        "branches": [sb.github.default_branch],
        "secrets": {"AGENT_APP_KEY": KEY_TEXT},
    }


def _manual_rows(out: str) -> list[str]:
    """The `manual` rows, asserted to end the output."""
    lines = out.splitlines()
    manual = [ln for ln in lines if ln.startswith("manual ")]
    assert lines[len(lines) - len(manual) :] == manual, lines
    return manual


def _row(manual: list[str], label: str) -> str:
    (row,) = [ln for ln in manual if ln.startswith(f"manual {label}: ")]
    return row
