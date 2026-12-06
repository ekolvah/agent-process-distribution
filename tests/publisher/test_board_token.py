"""Board calls of ``start_change`` and ``finish_propose`` carry the board token
(change agent-acts-as-a-github-app); the scenario name is the test name."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.publisher.delivery_fakes import (
    BOARD_FILE,
    CHANGE,
    GROUP0,
    PLACEHOLDER,
    START,
    TOKEN,
    Gh,
    board_call,
    board_home,
    creates,
    develops,
    load_script,
    make_change,
)


def _routed(gh: Gh, board: Gh) -> None:
    """Every Project call reached `board`, none reached `gh`."""
    assert board.calls and all(board_call(c) for c in board.calls)
    assert not any(board_call(c) for c in gh.calls)


def test_start_change_board_calls_carry_the_board_token(tmp_path: Path) -> None:
    """Scenario: Board token present — the Status read and `set_status` reach `board`; the
    branch, the plan commit and the comment reach `gh`."""
    start_change = load_script("start_change")
    root = make_change(tmp_path, tasks=GROUP0.format(token=TOKEN))
    gh, board = Gh(root=root), Gh(status="Planned", root=root)

    start_change.main(START, gh=gh, board=board, root=root)

    _routed(gh, board)
    assert len(board.edits()) == 1
    assert len(develops(gh)) == 1
    assert sum(c[:3] == ["gh", "issue", "comment"] for c in gh.calls) == 1


def test_finish_propose_board_calls_carry_the_board_token(tmp_path: Path) -> None:
    """Scenario: Board token present — the area check and `set_status` reach `board`;
    `gh issue create` reaches `gh`."""
    create = load_script("finish_propose")
    root = make_change(tmp_path, tasks=GROUP0.format(token=PLACEHOLDER))
    gh, board = Gh(), Gh()

    create.main([CHANGE, "--area", "Observability"], gh=gh, board=board, root=root)

    _routed(gh, board)
    assert len(creates(gh)) == 1
    assert len(board.edits()) == 2


def test_missing_board_token_creates_no_issue_or_branch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Scenario: Board token missing — both scripts exit 1 naming the file before any call:
    no issue, no branch."""
    board_home(tmp_path, monkeypatch, token=None)

    create = load_script("finish_propose")
    root = make_change(tmp_path / "a", tasks=GROUP0.format(token=PLACEHOLDER))
    gh = Gh()
    with pytest.raises(SystemExit) as exc:
        create.main([CHANGE, "--area", "Observability"], gh=gh, root=root)
    assert exc.value.code == 1 and gh.calls == []
    assert BOARD_FILE in capsys.readouterr().err

    start_change = load_script("start_change")
    root = make_change(tmp_path / "b", tasks=GROUP0.format(token=TOKEN))
    gh = Gh(root=root)
    with pytest.raises(SystemExit) as exc:
        start_change.main(START, gh=gh, root=root)
    assert exc.value.code == 1 and gh.calls == []
    assert BOARD_FILE in capsys.readouterr().err
