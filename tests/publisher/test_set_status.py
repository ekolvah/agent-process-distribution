"""``set_status`` of the OpenSpec delivery loop (change v2-1a-delivery-scripts).

One test per scenario of the change's spec deltas that a script can prove; the
scenario name is the test name. Scripts are imported inside the tests so that a
missing script fails its own scenario instead of erroring the whole module at
collection (``check_red`` counts a collection error as "not RED").
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from tests.publisher.delivery_fakes import (
    BOARD_FILE,
    BOARD_TOKEN,
    NO_AREA,
    PROJECT,
    Gh,
    board_call,
    board_home,
    load_script,
)


def test_tracking_issue_created() -> None:
    """Scenario: Tracking issue created — names resolve to ids, item-edit carries them."""
    set_status = load_script("set_status")
    gh = Gh()

    set_status.set_status(7, "In Progress", area="Observability", board=gh)

    edits = gh.edits()
    assert len(edits) == 2
    for cmd, field_id, option_id in zip(edits, ["F_STATUS", "F_AREA"], ["S_PROG", "A_OBS"]):
        assert cmd[cmd.index("--id") + 1] == "PVTI_7"
        assert cmd[cmd.index("--field-id") + 1] == field_id
        assert cmd[cmd.index("--project-id") + 1] == "PVT_1"
        assert cmd[cmd.index("--single-select-option-id") + 1] == option_id
    assert not any(c[:2] == ["gh", "api"] for c in gh.calls)


def test_area_field_drift(capsys: pytest.CaptureFixture[str]) -> None:
    """Scenario: Area field drift — an unknown option or no `Area` field → exit 2 naming the
    options or the fields, nothing changed."""
    set_status = load_script("set_status")
    gh = Gh()

    with pytest.raises(SystemExit) as exc:
        set_status.main(["7", "In Progress", "--area", "Urgent"], board=gh)

    assert exc.value.code == 2
    assert gh.edits() == []
    err = capsys.readouterr().err
    assert "Urgent" in err and "Observability" in err and "Distribution" in err

    gh = Gh(fields=NO_AREA)
    with pytest.raises(SystemExit) as exc:
        set_status.main(["7", "In Progress", "--area", "Observability"], board=gh)
    assert exc.value.code == 2
    assert gh.edits() == []
    assert "no field 'Area'" in capsys.readouterr().err


def test_area_only() -> None:
    """Scenario: Area only — Status is optional; nothing given at all is a usage error."""
    set_status = load_script("set_status")
    gh = Gh()

    set_status.main(["7", "--area", "Observability"], board=gh)

    edits = gh.edits()
    assert len(edits) == 1
    assert edits[0][edits[0].index("--field-id") + 1] == "F_AREA"
    assert edits[0][edits[0].index("--single-select-option-id") + 1] == "A_OBS"

    gh = Gh()
    with pytest.raises(SystemExit) as exc:
        set_status.main(["7"], board=gh)
    assert exc.value.code == 2
    assert gh.edits() == []


def test_linked_project_of_another_owner() -> None:
    """The Project's owner comes from its resourcePath, not from the repository's owner."""
    set_status = load_script("set_status")
    gh = Gh(projects=[{**PROJECT, "resourcePath": "/orgs/acme/projects/4"}])

    set_status.set_status(7, "In Progress", board=gh)

    owners = [c[c.index("--owner") + 1] for c in gh.calls if "--owner" in c]
    assert owners and set(owners) == {"acme"}


def test_several_linked_projects(capsys: pytest.CaptureFixture[str]) -> None:
    """Scenario: Several linked Projects — zero or several linked Projects → exit 2 naming them."""
    set_status = load_script("set_status")
    other = {"id": "PVT_2", "number": 5, "title": "Other"}
    gh = Gh(projects=[PROJECT, other])

    with pytest.raises(SystemExit) as exc:
        set_status.main(["7", "In Progress"], board=gh)

    assert exc.value.code == 2
    assert gh.edits() == []
    err = capsys.readouterr().err
    for project in (PROJECT, other):
        assert f"#{project['number']} {project['title']}" in err

    gh = Gh(projects=[])
    with pytest.raises(SystemExit) as exc:
        set_status.main(["7", "In Progress"], board=gh)
    assert exc.value.code == 2
    assert gh.edits() == []


def _recorder(fake: Gh) -> tuple[Any, list[dict[str, str] | None]]:
    """A `run_gh` that records each call's environment and answers as `fake`."""
    envs: list[dict[str, str] | None] = []

    def run(cmd: list[str], env: dict[str, str] | None = None) -> str:
        envs.append(env)
        return fake(cmd)

    return run, envs


def test_board_calls_carry_the_board_token(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Scenario: Board token present — every board call runs with the board token as
    `GH_TOKEN` alone, never the session's identity."""
    set_status = load_script("set_status")
    board = set_status.board_gh
    board_home(tmp_path, monkeypatch)
    fake = Gh()
    run, envs = _recorder(fake)
    monkeypatch.setattr(set_status, "run_gh", run)

    set_status.main(["7", "In Progress", "--area", "Observability"], board=board)

    assert len(fake.edits()) == 2
    assert fake.calls and all(board_call(c) for c in fake.calls)
    assert len(envs) == len(fake.calls)
    for env in envs:
        assert env is not None and env["GH_TOKEN"] == BOARD_TOKEN
        assert "GITHUB_TOKEN" not in env and "GH_CONFIG_DIR" not in env


def test_missing_board_token_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Scenario: Board token missing — exit 1 naming the file, no `gh` call."""
    set_status = load_script("set_status")
    board = set_status.board_gh
    board_home(tmp_path, monkeypatch, token=None)
    fake = Gh()
    run, envs = _recorder(fake)
    monkeypatch.setattr(set_status, "run_gh", run)

    with pytest.raises(SystemExit) as exc:
        set_status.main(["7", "In Progress"], board=board)

    assert exc.value.code == 1
    assert envs == [] and fake.calls == []
    assert BOARD_FILE in capsys.readouterr().err
