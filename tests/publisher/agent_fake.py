"""The agent's calls of the installer tests' `FakeGitHub` (change agent-acts-as-a-github-app):
the App's repository name and the board token's reads."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from tests.publisher import init_harness as h


class AgentGitHub:
    """Mixed into `init_harness.FakeGitHub`, whose state these handlers read."""

    board: dict[str, frozenset[str]]
    faults: dict[str, str]
    logins: dict[str, str]
    projects: list[Any]

    def _login(
        self, args: list[str], input: str | None, env: dict[str, str] | None
    ) -> subprocess.CompletedProcess[str]:
        """`gh auth login --with-token` writes the token on standard input into the call's
        `GH_CONFIG_DIR` and records it in `logins` under that directory."""
        assert env is not None and input, (args, env)
        directory = Path(env["GH_CONFIG_DIR"])
        (directory / "hosts.yml").write_text(f"github.com:\n  oauth_token: {input}\n", "utf-8")
        self.logins[str(directory)] = input
        return h._done(args)

    def _agent_route(
        self, args: list[str], token: str | None
    ) -> subprocess.CompletedProcess[str] | None:
        """The App's repository name and the board token's reads (change
        agent-acts-as-a-github-app)."""
        if args[:2] == ["repo", "view"] and "nameWithOwner" in args:
            assert args[2:] == ["--json", "nameWithOwner", "-q", ".nameWithOwner"], args
            return h._done(args, out=f"{h.OWNER}/{h.REPO_NAME}\n")
        if args[:2] == ["api", "graphql"] and "viewerCanUpdate" in args[-1]:
            return self._board_read(args, token)
        if args[:2] == ["project", "field-list"]:
            return self._field_list(args, token)
        return None

    def _board_read(self, args: list[str], token: str | None) -> subprocess.CompletedProcess[str]:
        """`manual.PROJECT_READ` of the linked Project with a board token."""
        if "board-read" in self.faults:
            err = (
                f"gh: Could not resolve to a Repository with the name '{h.OWNER}/{h.REPO_NAME}'.\n"
            )
            return h._done(args, code=1, err=err)
        if token not in self.board:
            return h._done(args, None, code=1, err="HTTP 401: Bad credentials\n")
        can = "project" in self.board[token]
        project = {"projectV2": {"viewerCanUpdate": can}}
        return h._done(args, {"data": {"repositoryOwner": project}})

    def _field_list(self, args: list[str], token: str | None) -> subprocess.CompletedProcess[str]:
        """`set_status`'s `gh project field-list <N> --owner <owner> --format json`."""
        scopes = self.board.get(str(token), frozenset())
        missing = sorted({"project", "read:org", "read:discussion"} - scopes)
        if missing:
            err = f"error: your authentication token is missing required scopes [{' '.join(missing)}]\n"
            return h._done(args, code=1, err=err)
        (project,) = [p for p in self.projects if str(p.number) == args[2]]
        fields = [{"id": project.field_id, "name": "Area"}, {"id": "status", "name": "Status"}]
        return h._done(args, {"fields": fields})
