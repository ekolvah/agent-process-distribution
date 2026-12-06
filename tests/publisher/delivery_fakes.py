"""Fakes of the delivery-script tests: the script loader and the fake `gh`."""

from __future__ import annotations

import importlib
import importlib.util
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SKILL_SCRIPTS = ROOT / "skills" / "agent-process" / "scripts"
PROJECT = {"id": "PVT_1", "number": 4, "title": "Board", "resourcePath": "/users/owner/projects/4"}
FIELDS = {
    "fields": [
        {
            "id": "F_STATUS",
            "name": "Status",
            "type": "ProjectV2SingleSelectField",
            "options": [
                {"id": "S_TODO", "name": "Todo"},
                {"id": "S_PLAN", "name": "Planned"},
                {"id": "S_PROG", "name": "In Progress"},
            ],
        },
        {
            "id": "F_AREA",
            "name": "Area",
            "type": "ProjectV2SingleSelectField",
            "options": [
                {"id": "A_OBS", "name": "Observability"},
                {"id": "A_DIST", "name": "Distribution"},
                {"id": "A_TOK", "name": "Token efficiency"},
            ],
        },
    ]
}
NO_AREA = {"fields": [f for f in FIELDS["fields"] if f["name"] != "Area"]}


def load_script(name: str) -> Any:
    path = SKILL_SCRIPTS / f"{name}.py"
    if path.is_file():
        module_name = f"agent_process_skill_{name}"
        if module_name in sys.modules:
            return sys.modules[module_name]
        spec = importlib.util.spec_from_file_location(module_name, path)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        sys.path.insert(0, str(SKILL_SCRIPTS))
        try:
            spec.loader.exec_module(module)
        finally:
            sys.path.remove(str(SKILL_SCRIPTS))
        return module
    return importlib.import_module(f"scripts.{name}")


class Gh:
    """Fake `gh`: answers by command shape, records every call.

    `status` is what `gh issue view --json projectItems` reports for the issue on the
    linked Project (`None`: the issue is no item of it); `other_items` are the issue's items
    on other Projects, `(title, status)` each, listed first; `fail_on` is a command head
    that raises as `run_gh` does on a non-zero exit; `fields` is what `field-list` prints.
    `root` is the main worktree `git worktree list --porcelain` lists, and `git -C <root> rev-parse --path-format=absolute --git-path info/exclude` answers
    `<root>/.git/info/exclude` and `--git-common-dir` answers `<root>/.git`; `pr_states` and
    `pr_heads` answer `gh pr view <branch> --json state,headRefOid` (a branch absent from
    `pr_states` raises as `run_gh` does on `no pull requests found`); `git_runner`, when
    given, runs every `git` command and `gh issue develop` pushes the branch through it;
    without it `git for-each-ref` lists no branch and `git remote prune` prunes nothing.
    """

    def __init__(  # noqa: PLR0913 -- keyword-only fake knobs, one per gh answer
        self,
        *,
        projects: list[dict] | None = None,
        status: str | None = "Planned",
        other_items: Sequence[tuple[str, str]] = (),
        fail_on: list[str] | None = None,
        remote_branch: bool = False,
        fields: dict | None = None,
        root: Path | None = None,
        pr_states: dict[str, str] | None = None,
        pr_heads: dict[str, str] | None = None,
        git_runner: Callable[[list[str]], str] | None = None,
    ) -> None:
        self.calls: list[list[str]] = []
        self.projects = [PROJECT] if projects is None else projects
        self.status = status
        self.other_items = list(other_items)
        self.fail_on = fail_on
        self.remote_branch = remote_branch
        self.fields = FIELDS if fields is None else fields
        self.root = root
        self.pr_states = pr_states or {}
        self.pr_heads = pr_heads or {}
        self.git_runner = git_runner

    def _listing(self) -> str:
        """What `git worktree list --porcelain` prints for the main worktree alone: forward
        slashes, a blank line after the entry."""
        assert self.root is not None, "the fake lists worktrees of `root` only"
        return f"worktree {self.root.as_posix()}\nHEAD 0123abcd\nbranch refs/heads/main\n\n"

    def __call__(self, cmd: list[str]) -> str:  # noqa: C901, PLR0911, PLR0912 -- baseline: fake gh answers one branch per command shape
        self.calls.append(cmd)
        head = cmd[:3]
        if self.fail_on is not None and cmd[: len(self.fail_on)] == self.fail_on:
            raise RuntimeError(f"`{' '.join(cmd)}` failed (rc=1): boom")
        if cmd[0] == "git" and self.git_runner is not None:
            return self.git_runner(cmd)
        if head == ["git", "ls-remote", "--heads"]:
            return f"0123abcd\trefs/heads/{cmd[-1]}\n" if self.remote_branch else ""
        if head in (
            ["git", "fetch", "origin"],
            ["git", "worktree", "add"],
            ["git", "remote", "prune"],
        ) or cmd[:2] == ["git", "for-each-ref"]:
            return ""
        if cmd == ["git", "worktree", "list", "--porcelain"]:
            return self._listing()
        if cmd[:2] == ["git", "-C"] and cmd[3:] == [
            "rev-parse",
            "--path-format=absolute",
            "--git-path",
            "info/exclude",
        ]:
            assert self.root is not None, "the fake resolves `info/exclude` of `root` only"
            return f"{self.root / '.git' / 'info' / 'exclude'}\n"
        if cmd[:2] == ["git", "-C"] and cmd[3:] == [
            "rev-parse",
            "--path-format=absolute",
            "--git-common-dir",
        ]:
            assert self.root is not None, "the fake resolves the common dir of `root` only"
            return f"{self.root / '.git'}\n"
        if cmd[:2] == ["git", "-C"] and cmd[3:] == ["status", "--porcelain"]:
            return ""
        if cmd[:2] == ["git", "-C"] and cmd[3] in ("add", "commit"):
            return ""
        if head == ["git", "worktree", "remove"]:
            return ""
        if head == ["gh", "pr", "view"]:
            if cmd[3] not in self.pr_states:
                raise RuntimeError(
                    f'`{" ".join(cmd)}` failed (rc=1): no pull requests found for branch "{cmd[3]}"'
                )
            return json.dumps(
                {"state": self.pr_states[cmd[3]], "headRefOid": self.pr_heads.get(cmd[3])}
            )
        if head == ["gh", "issue", "view"] and "projectItems" in cmd:
            # The shape `gh issue view 144 --json projectItems` printed: `title` is the
            # Project's title, one entry per Project the issue is an item of (v2-2f).
            items: list[tuple[object, str]] = [(t, s) for t, s in self.other_items]
            if self.status is not None:
                items.append((PROJECT["title"], self.status))
            return json.dumps(
                {
                    "projectItems": [
                        {"status": {"optionId": "S_X", "name": s}, "title": t} for t, s in items
                    ]
                }
            )
        if head == ["gh", "issue", "develop"]:
            if self.git_runner is not None:
                name = cmd[cmd.index("--name") + 1]
                self.git_runner(["git", "push", "origin", f"main:refs/heads/{name}"])
            return "github.com/owner/repo/tree/branch\n"
        if head == ["gh", "issue", "comment"]:
            return "https://github.com/owner/repo/issues/7#issuecomment-1\n"
        if head == ["gh", "issue", "create"]:
            return "https://github.com/owner/repo/issues/7\n"
        if head == ["gh", "repo", "view"]:
            # `Nodes` with a capital N is what gh 2.87.3 prints for `--json projectsV2`.
            return json.dumps(
                {
                    "owner": {"login": "owner"},
                    "name": "repo",
                    "projectsV2": {"Nodes": self.projects},
                }
            )
        if head == ["gh", "issue", "view"]:
            return json.dumps({"url": "https://github.com/owner/repo/issues/7"})
        if head == ["gh", "api", "graphql"]:
            raise AssertionError("set_status must read the linked Project with gh repo view")
        if head == ["gh", "project", "field-list"]:
            return json.dumps(self.fields)
        if head == ["gh", "project", "item-add"]:
            return json.dumps({"id": "PVTI_7"})
        if head == ["gh", "project", "item-edit"]:
            return ""
        raise AssertionError(f"unexpected gh call: {cmd}")

    def edits(self) -> list[list[str]]:
        return [c for c in self.calls if c[:3] == ["gh", "project", "item-edit"]]


# A change fixture shared by the start and binding tests.
CHANGE = "v2-9-example"
START = [CHANGE, "--planner", "Claude", "--implementer", "Claude"]
PLACEHOLDER = "tracking issue <N>"
# Fixture numbers are built, so the `no-issue-refs` hook does not read them as references.
ISSUE = 7
TOKEN = f"tracking issue {ISSUE}"
GROUP0 = (
    "- [ ] 0.1 `python skills/agent-process/scripts/start_change.py v2-9-example …` ({token})\n"
)
_CLASSES = ("simpler", "map", "red", "platform", "replaced", "catcher", "length", "bespoke")


def fake_review(verdict: str = "approve") -> dict[str, Any]:
    """A review valid against the skill's schema: every class checked and `ok`."""
    return {
        "verdict": verdict,
        "round": 1,
        "reviewer": "architect-reviewer",
        "reasoning": "r",
        "classes": {name: {"evidence": "read", "result": "ok"} for name in _CLASSES},
        "scenario_coverage": [],
    }


def make_change(
    tmp_path: Path,
    *,
    verdict: str = "approve",
    tasks: str,
    review: dict[str, Any] | None = None,
    config: bytes | None = None,
) -> Path:
    """A change directory under `tmp_path` with the three files the scripts read, in a
    consumer whose `openspec/config.yaml` records the skill's release unless `config` is given."""
    change_dir = tmp_path / "openspec" / "changes" / CHANGE
    change_dir.mkdir(parents=True)
    if config is None:
        config = load_script("init").render_config_block().encode("utf-8")
    (tmp_path / "openspec" / "config.yaml").write_bytes(config)
    (change_dir / "architect-review.json").write_text(
        json.dumps(review or fake_review(verdict)), encoding="utf-8"
    )
    (change_dir / "tasks.md").write_text(tasks, encoding="utf-8")
    (change_dir / "proposal.md").write_text(
        "## Why\n\nA fixture.\n\n## Standard approach\n\nnone found: fixture\n", encoding="utf-8"
    )
    return tmp_path


def develops(gh: Gh) -> list[list[str]]:
    return [c for c in gh.calls if c[:3] == ["gh", "issue", "develop"]]


def creates(gh: Gh) -> list[list[str]]:
    return [c for c in gh.calls if c[:3] == ["gh", "issue", "create"]]


BOARD_TOKEN = "ghp_sentinel_board_token"  # pragma: allowlist secret
BOARD_FILE = "~/.claude/agent-process-board-token"


def board_home(tmp_path: Path, monkeypatch: Any, *, token: str | None = BOARD_TOKEN) -> Path:
    """A home whose board token file holds `token` (`None`: no file), as `HOME` and
    `USERPROFILE`, beside a session's identity variables the board calls must drop."""
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    if token is not None:
        (home / ".claude" / "agent-process-board-token").write_text(f"{token}\n", encoding="utf-8")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("GH_TOKEN", "ghs_session_token")
    monkeypatch.setenv("GITHUB_TOKEN", "ghs_session_token")
    monkeypatch.setenv("GH_CONFIG_DIR", str(tmp_path / "agent-gh"))
    return home


def board_call(cmd: list[str]) -> bool:
    """A Project call: the linked Project, the issue's items or URL, fields and items."""
    return cmd[:2] == ["gh", "project"] or cmd[:3] in (
        ["gh", "repo", "view"],
        ["gh", "issue", "view"],
    )
