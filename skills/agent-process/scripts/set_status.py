#!/usr/bin/env python3
"""Set an issue's Status and/or Area in the repository's GitHub Project by name.

Usage: python skills/agent-process/scripts/set_status.py <N> ["<Status>"] [--area "<Area>"]

The process writes two Statuses: "Planned" at the end of the propose run and "In Progress"
at the start of the apply; "Todo" and "Done" are the Project's own workflows. The Project is
the single one linked to the repository; field and option ids are resolved from their names
on every run, so no generated settings file is needed. Exit 2 when neither field is given,
when a name does not resolve (the options are listed; nothing is changed) or when zero or
several Projects are linked (they are named); exit 1 when `gh` fails. Every call runs with
the board token of `~/.claude/agent-process-board-token` alone (ADR 0050); exit 1 naming
the file when it is missing, before any call.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Callable
from typing import Any

Gh = Callable[[list[str]], str]


def run_gh(cmd: list[str], env: dict[str, str] | None = None) -> str:
    """Run `gh`; a non-zero exit raises with the captured stderr (visible failure)."""
    result = subprocess.run(cmd, text=True, capture_output=True, encoding="utf-8", env=env)
    if result.stdout is None or result.stderr is None:
        raise RuntimeError(f"`{' '.join(cmd)}`: broken capture (stdout or stderr is None)")
    if result.returncode != 0:
        detail = result.stderr.strip() or "no stderr"
        raise RuntimeError(f"`{' '.join(cmd)}` failed (rc={result.returncode}): {detail}")
    return result.stdout


# The variables that pick `gh`'s identity over its stored active account; a session holds
# `GH_CONFIG_DIR` naming the App's token (ADR 0050).
IDENTITY_VARS = ("GH_TOKEN", "GITHUB_TOKEN", "GH_CONFIG_DIR")


def identity_env(token: str | None = None) -> dict[str, str]:
    """This environment without `IDENTITY_VARS`, plus `GH_TOKEN` when `token` is given."""
    env = {k: v for k, v in os.environ.items() if k not in IDENTITY_VARS}
    return env if token is None else {**env, "GH_TOKEN": token}


def person_env() -> dict[str, str]:
    """This environment without `IDENTITY_VARS`, so `gh` runs as its stored active account."""
    return identity_env()


def person_gh(cmd: list[str]) -> str:
    """Run `gh` as its stored active account."""
    return run_gh(cmd, person_env())


def board_token() -> str:
    """`manual.board_token()`; its reason raises `RuntimeError` (exit 1 before any write)."""
    import manual  # here: manual imports app_token, which imports this module

    try:
        return manual.board_token()
    except (manual.NoAgentToken, manual.Unreadable) as exc:
        raise RuntimeError(f"board token: {exc}") from None


def board_gh(cmd: list[str]) -> str:
    """Run `gh` with the board token alone: no session identity reaches a board call."""
    return run_gh(cmd, identity_env(board_token()))


def _json(gh: Gh, cmd: list[str]) -> Any:
    out = gh(cmd)
    try:
        return json.loads(out)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"`{' '.join(cmd)}` returned no JSON: {out!r}") from exc


def _repo(gh: Gh) -> tuple[str, str, list[dict[str, Any]]]:
    """Owner, name and the Projects linked to the repository (gh prints them under `Nodes`)."""
    data = _json(gh, ["gh", "repo", "view", "--json", "owner,name,projectsV2"])
    linked = data.get("projectsV2") or {}
    projects = linked.get("Nodes", linked.get("nodes")) or []
    return str(data["owner"]["login"]), str(data["name"]), list(projects)


def _linked_project(owner: str, name: str, projects: list[dict[str, Any]]) -> dict[str, Any]:
    """The board is the one Project linked to the repository; zero or several is an error."""
    if len(projects) == 1:
        return projects[0]
    named = ", ".join(f"#{p['number']} {p['title']}" for p in projects) or "none linked"
    raise ValueError(
        f"expected exactly one Project linked to {owner}/{name}, found: {named}; "
        "link the board (repository → Projects) and unlink the rest"
    )


def _project_owner(project: dict[str, Any]) -> str:
    """`gh project … --owner` takes the Project's owner, which need not be the repository's.

    The linked Project's `resourcePath` is `/users/<login>/projects/N` or
    `/orgs/<login>/projects/N`; no other field of `gh repo view --json projectsV2` names it.
    """
    parts = str(project.get("resourcePath", "")).strip("/").split("/")
    if len(parts) != 4 or parts[0] not in ("users", "orgs") or parts[2] != "projects":
        raise RuntimeError(f"cannot read the Project owner from resourcePath {project!r}")
    return parts[1]


def _issue_url(gh: Gh, number: int) -> str:
    data = _json(gh, ["gh", "issue", "view", str(number), "--json", "url"])
    return str(data["url"])


def _fields(gh: Gh, owner: str, project: dict[str, Any]) -> dict[str, dict[str, Any]]:
    data = _json(
        gh,
        [
            "gh",
            "project",
            "field-list",
            str(project["number"]),
            "--owner",
            owner,
            "--format",
            "json",
        ],
    )
    return {str(f["name"]): f for f in data["fields"]}


def _options(fields: dict[str, dict[str, Any]], field_name: str) -> dict[str, str]:
    field = fields.get(field_name)
    if field is None:
        raise ValueError(f"no field {field_name!r} in the Project; fields: {', '.join(fields)}")
    return {str(o["name"]): str(o["id"]) for o in field.get("options") or []}


def _option_id(fields: dict[str, dict[str, Any]], field_name: str, option_name: str) -> str:
    options = _options(fields, field_name)
    try:
        return options[option_name]
    except KeyError:
        raise ValueError(
            f"unknown {field_name} option {option_name!r}; options: {', '.join(options)}"
        ) from None


def _item_add(gh: Gh, owner: str, project: dict[str, Any], url: str) -> str:
    """`item-add` on an issue that is already an item returns the same item id (exit 0)."""
    data = _json(
        gh,
        [
            "gh",
            "project",
            "item-add",
            str(project["number"]),
            "--owner",
            owner,
            "--url",
            url,
            "--format",
            "json",
        ],
    )
    item_id = data.get("id")
    if not item_id:
        raise RuntimeError(f"`gh project item-add` returned no item id: {data!r}")
    return str(item_id)


def _item_edit(gh: Gh, project_id: str, item_id: str, field_id: str, option_id: str) -> None:
    gh(
        [
            "gh",
            "project",
            "item-edit",
            "--id",
            item_id,
            "--field-id",
            field_id,
            "--project-id",
            project_id,
            "--single-select-option-id",
            option_id,
        ]
    )


def _board(gh: Gh) -> tuple[str, dict[str, Any], dict[str, dict[str, Any]]]:
    """The linked Project's owner, the Project and its fields by name."""
    owner, name, projects = _repo(gh)
    project = _linked_project(owner, name, projects)
    project_owner = _project_owner(project)
    return project_owner, project, _fields(gh, project_owner, project)


def area_options(board: Gh = board_gh) -> list[str]:
    """The `Area` options of the linked Project, for the planner to choose from."""
    return list(_options(_board(board)[2], "Area"))


def check_area(area: str, board: Gh = board_gh) -> None:
    """Resolve `area` on the linked Project without writing (the check before an issue exists)."""
    _option_id(_board(board)[2], "Area", area)


def status(number: int, board: Gh = board_gh) -> str:
    """The Status name of the issue's item on the linked Project — the one `set_status`
    writes, matched by title (`gh issue view --json projectItems` prints one entry per
    Project with the Project's `title`); `none` when the issue is no item of it."""
    owner, name, projects = _repo(board)
    linked = str(_linked_project(owner, name, projects)["title"])
    out = board(["gh", "issue", "view", str(number), "--json", "projectItems"])
    try:
        items = json.loads(out)["projectItems"]
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise RuntimeError(
            f"`gh issue view {number} --json projectItems` returned {out!r}"
        ) from exc
    for item in items:
        if str(item.get("title")) == linked:
            return str((item.get("status") or {}).get("name") or "none")
    return "none"


def set_status(
    number: int, status: str | None = None, *, area: str | None = None, board: Gh = board_gh
) -> None:
    """Set Status and/or Area of issue `number`; every name resolves before any write."""
    if status is None and area is None:
        raise ValueError("nothing to set: give a Status, --area, or both")
    project_owner, project, fields = _board(board)
    writes = []
    for field_name, option_name in (("Status", status), ("Area", area)):
        if option_name is not None:
            option_id = _option_id(fields, field_name, option_name)
            writes.append((str(fields[field_name]["id"]), option_id))
    item_id = _item_add(board, project_owner, project, _issue_url(board, number))
    for field_id, option_id in writes:
        _item_edit(board, str(project["id"]), item_id, field_id, option_id)


def main(argv: list[str] | None = None, *, board: Gh = board_gh) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("issue", type=int, help="issue number")
    parser.add_argument("status", nargs="?", help='Status option name: "Planned" or "In Progress"')
    parser.add_argument("--area", help='Area option name, e.g. "Observability"')
    ns = parser.parse_args(argv)
    try:
        set_status(ns.issue, ns.status, area=ns.area, board=board)
    except (KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
    done = [f"status {ns.status}"] if ns.status else []
    if ns.area:
        done.append(f"area {ns.area}")
    print(f"ok: issue #{ns.issue} {', '.join(done)}")


if __name__ == "__main__":
    main()
