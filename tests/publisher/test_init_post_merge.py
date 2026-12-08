"""The agent identity and the post-merge steps of the installer (change
init-runs-post-merge-steps): `after-merge` before the installation PR is merged, written by
the confirmed run after it, against the `FakeGitHub` of `init_harness.py` and the App double of
`app_fakes.py` (change agent-acts-as-a-github-app)."""

from __future__ import annotations

import json
from types import ModuleType
from typing import Callable

import pytest

from tests.publisher.app_fakes import CLIENT_ID, KEY_TEXT, SLUG, TOKEN, WRITE
from tests.publisher.init_harness import (
    BOARD_TOKEN,
    HOST,
    IDENTITY_VARS,
    LINE,
    OWNER,
    REPO_NAME,
    Runner,
    Sandbox,
    _installed,
    agent_app,
    board_token,
    check_run,
    git,
    install,
    load_init,
)
from tests.publisher.init_reads import (
    APPROVAL,
    CUSTOM_BRANCHES,
    TEMPLATES,
    _done_states,
    _gh_kind,
    _manual_rows,
    _pushes,
    _row,
)

IDENTITY_FIX = "Install's Prepare in the agent-process skill"
BOARD_FIX = "Install's Prepare"
SENTINELS = (KEY_TEXT, TOKEN, BOARD_TOKEN)
INSTALLATION = f"/repos/{OWNER}/{REPO_NAME}/installation"


def _secret_free(text: str) -> None:
    """Spec: The agent's credentials stay out of output."""
    assert not [sentinel for sentinel in SENTINELS if sentinel in text], text


def _refused(init: ModuleType, status: int) -> Callable[[Sandbox], None]:
    def arrange(sb: Sandbox) -> None:
        error = init.app_token.HttpError(status, f"GET {INSTALLATION}: HTTP {status}")
        agent_app(sb).faults[INSTALLATION] = error

    return arrange


def _permissions(permissions: dict[str, str]) -> Callable[[Sandbox], None]:
    def arrange(sb: Sandbox) -> None:
        agent_app(sb).permissions = permissions

    return arrange


def _no_app_id(sb: Sandbox) -> None:
    git("config", "--unset-all", "agent-process.app-id", cwd=sb.root)


def _no_key(sb: Sandbox) -> None:
    (sb.home / ".claude" / "agent-process-app.pem").unlink()


IDENTITY_PENDING = {
    "app-id-unset": (lambda init: _no_app_id, "git config agent-process.app-id is not set"),
    "key-missing": (lambda init: _no_key, "~/.claude/agent-process-app.pem"),
    "jwt-refused": (lambda init: _refused(init, 401), "refused the App's JWT"),
    "not-installed": (
        lambda init: _refused(init, 404),
        f"App not installed on {OWNER}/{REPO_NAME}",
    ),
    "actions-read": (
        lambda init: _permissions({**WRITE, "actions": "read"}),
        "actions: write",
    ),
    "administration": (
        lambda init: _permissions({**WRITE, "administration": "write"}),
        "administration: write",
    ),
}


@pytest.mark.parametrize("case", list(IDENTITY_PENDING))
def test_agent_identity_pending_is_manual(
    sandbox: Sandbox,
    capfd: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    case: str,
) -> None:
    """Scenarios: Identity pending; Onboarding without the App — each reason of
    `app_token.installation`, whatever the session's environment."""
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.delenv("GIT_CONFIG_GLOBAL", raising=False)  # the sandbox's HOME holds it
    monkeypatch.setenv("GH_TOKEN", "person-token")
    sandbox.github.allow_auto_merge = True
    init = load_init()
    arrange, named = IDENTITY_PENDING[case]
    arrange(init)(sandbox)
    assert install(init, sandbox, "--dry-run") == 2
    printed = capfd.readouterr()
    (conflict,) = [ln for ln in printed.out.splitlines() if ln.startswith("conflict ")]
    assert conflict.startswith("conflict onboarding-pr: "), conflict
    assert named in conflict and IDENTITY_FIX in conflict, conflict
    row = _row(_manual_rows(printed.out), "agent-identity")
    assert "(cannot read: " not in row, row
    assert named in row and IDENTITY_FIX in row, row
    _secret_free(printed.out + printed.err)


def test_agent_identity_holds(
    sandbox: Sandbox, capfd: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Scenario: Identity holds — the App's installation read with its JWT, not the session's
    token, and no token minted."""
    monkeypatch.setenv("GH_TOKEN", "person-token")
    http = agent_app(sandbox)
    init = load_init()
    assert install(init, sandbox, "--dry-run") == 0
    printed = capfd.readouterr()
    manual = _manual_rows(printed.out)
    assert not [ln for ln in manual if ln.startswith("manual agent-identity: ")], manual
    # JWT reads only: the installation and, for `merge-app`, the App's client id.
    assert http.calls and {call[:2] for call in http.calls} == {
        ("GET", INSTALLATION),
        ("GET", "/app"),
    }
    assert "person-token" not in {call[2] for call in http.calls}
    _secret_free(printed.out + printed.err)


def _no_project_write(sb: Sandbox) -> None:
    """The board token reads only: its scopes carry no `project` write."""
    sb.github.board["ghp_sentinel_read_only"] = frozenset({"read:org", "read:discussion"})
    board_token(sb, "ghp_sentinel_read_only")


def _no_read_org(sb: Sandbox) -> None:
    sb.github.board[BOARD_TOKEN] = frozenset({"project", "read:discussion"})
    board_token(sb)


def _unreadable(sb: Sandbox) -> None:
    sb.github.faults["board-read"] = "private"
    board_token(sb)


@pytest.mark.parametrize(
    ("arrange", "named"),
    [
        pytest.param(lambda sb: None, "~/.claude/agent-process-board-token", id="file-missing"),
        pytest.param(_no_project_write, "viewerCanUpdate false", id="cannot-update"),
        pytest.param(_no_read_org, "read:org", id="field-list-refused"),
        pytest.param(_unreadable, "cannot read", id="repository-unreadable"),
    ],
)
def test_agent_board_pending_is_manual(
    sandbox: Sandbox,
    capfd: pytest.CaptureFixture[str],
    arrange: Callable[[Sandbox], None],
    named: str,
) -> None:
    """Scenario: Board token missing — on the linked Project the installation PR left."""
    init = load_init()
    agent_app(sandbox)
    _installed(init, sandbox)
    arrange(sandbox)
    capfd.readouterr()
    install(init, sandbox, "--dry-run")
    printed = capfd.readouterr()
    row = _row(_manual_rows(printed.out), "agent-board")
    assert named in row and BOARD_FIX in row, row
    _secret_free(printed.out + printed.err)


def test_agent_board_before_a_project(sandbox: Sandbox, capfd: pytest.CaptureFixture[str]) -> None:
    """Scenario: Board token before a Project — the file alone, no request with its token."""
    init = load_init()
    assert install(init, sandbox, "--dry-run") == 0
    row = _row(_manual_rows(capfd.readouterr().out), "agent-board")
    assert "~/.claude/agent-process-board-token" in row, row
    board_token(sandbox)
    assert install(init, sandbox, "--dry-run") == 0
    printed = capfd.readouterr()
    manual = _manual_rows(printed.out)
    assert not [ln for ln in manual if ln.startswith("manual agent-board: ")], manual
    assert not [args for token, args in sandbox.github.tokened if token == BOARD_TOKEN]
    _secret_free(printed.out + printed.err)


def test_agent_board_holds(
    sandbox: Sandbox, capfd: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Scenario: Board token holds — its `viewerCanUpdate` and `field-list` reads alone carry it."""
    init = load_init()
    agent_app(sandbox)
    _installed(init, sandbox)
    board_token(sandbox)
    monkeypatch.setenv("GH_TOKEN", "person-token")
    capfd.readouterr()
    calls = len(sandbox.github.calls)
    install(init, sandbox, "--dry-run")
    printed = capfd.readouterr()
    manual = _manual_rows(printed.out)
    assert not [ln for ln in manual if ln.startswith("manual agent-board: ")], manual
    boarded = [args for args, env in sandbox.github.calls[calls:] if _board_env(env)]
    assert [args[:2] for args in boarded] == [["api", "graphql"], ["project", "field-list"]]
    _secret_free(printed.out + printed.err)


def _board_env(env: dict[str, str] | None) -> bool:
    return env is not None and env.get("GH_TOKEN") == BOARD_TOKEN


# --- the post-merge steps (change init-runs-post-merge-steps) ----------------------------

POST_MERGE = ["protection", "agent-variable", "approval-ruleset", "auto-merge", "merge-app"]
PROCESS_RULESET = json.loads((TEMPLATES / "ruleset.json").read_text(encoding="utf-8"))
# Words only a post-merge transition's or a Project's `gh` call carries.
PERSON_CALLS = ("rulesets", "check-runs", "environments", "projectsV2", "projectV2", "ProjectV2")


def _person_call(args: list[str]) -> bool:
    """A post-merge, Project, secret or variable call: the person's, not the session's."""
    text = " ".join(args)
    commands = (["pr", "view"], ["repo", "edit"])
    owned = args[0] in {"project", "secret", "variable"} or args[:2] in commands
    return owned or any(word in text for word in PERSON_CALLS)


def _post_merge(out: str) -> list[tuple[str, str]]:
    """The post-merge lines as (status, label), in printed order."""
    return [(status, label) for status, label in LINE.findall(out) if label in POST_MERGE]


def _merged(init: ModuleType, sb: Sandbox) -> None:
    """The installation PR opened by a confirmed run, then merged."""
    _installed(init, sb)
    (pull,) = sb.github.pulls
    pull["state"] = "MERGED"


def _non_reads(runner: Runner) -> list[str]:
    return sorted(kind for kind in map(_gh_kind, runner.gh()) if kind != "read")


def test_post_merge_waits_for_the_merge(
    sandbox: Sandbox, capfd: pytest.CaptureFixture[str]
) -> None:
    """Scenarios: Before the merge; Dry-run. The PR body lists the `after-merge` lines; a
    rerun that meets the PR open with another list rewrites it."""
    init = load_init()
    runner = Runner(init, HOST, sandbox.github)
    assert install(init, sandbox, "--confirm", runner=runner) == 0
    out = capfd.readouterr().out
    assert _post_merge(out) == [("after-merge", label) for label in POST_MERGE], out
    (pull,) = sandbox.github.pulls
    for label in POST_MERGE:
        assert f"after-merge {label}:" in pull["body"], (label, pull["body"])
    assert SLUG in pull["body"]
    _secret_free(out + pull["body"])
    sandbox.github.variables["AGENT_BOT"] = SLUG
    runner.log.clear()
    assert install(init, sandbox, "--dry-run", runner=runner) == 0
    out = capfd.readouterr().out
    assert ("unchanged", "agent-variable") in _post_merge(out), out
    assert _non_reads(runner) == []
    assert install(init, sandbox, "--confirm", runner=runner) == 0
    assert _non_reads(runner) == ["login", "pr-edit"]
    assert pull["body"].startswith(f"Closes #{sandbox.github.issues[0]['number']}"), pull["body"]
    assert "after-merge protection:" in pull["body"], pull["body"]
    assert "after-merge agent-variable:" not in pull["body"], pull["body"]
    runner.log.clear()
    assert install(init, sandbox, "--confirm", runner=runner) == 0
    assert _non_reads(runner) == []


def test_post_merge_upgrade_done_is_unchanged(
    sandbox: Sandbox, capfd: pytest.CaptureFixture[str]
) -> None:
    """Scenario: Upgrade with the steps done — the PR is open and every state is done."""
    init = load_init()
    agent_app(sandbox)
    _installed(init, sandbox)
    _done_states(sandbox)
    capfd.readouterr()
    assert install(init, sandbox, "--dry-run") == 0
    out = capfd.readouterr().out
    assert _post_merge(out) == [("unchanged", label) for label in POST_MERGE], out
    assert "after-merge" not in out


def test_post_merge_steps_are_written(
    sandbox: Sandbox, capfd: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Scenarios: After the merge; Post-merge run; A clone with the agent's identity."""
    init = load_init()
    agent_app(sandbox)
    board_token(sandbox)
    _merged(init, sandbox)
    monkeypatch.setenv("GH_TOKEN", "person-session-token")
    monkeypatch.setenv("GITHUB_TOKEN", "person-session-token")
    monkeypatch.setenv("GH_CONFIG_DIR", str(sandbox.home / "agent-gh"))
    runner = Runner(init, HOST, sandbox.github)
    calls = len(sandbox.github.calls)
    capfd.readouterr()
    assert install(init, sandbox, "--confirm", runner=runner) == 0
    printed = capfd.readouterr()
    out = printed.out
    statuses = _post_merge(out)
    assert [label for status, label in statuses if status == "written"] == POST_MERGE, out
    _secret_free(printed.out + printed.err)
    writes = ["ruleset", "ruleset", "variable", "auto-merge", "variable", "environment"]
    assert _non_reads(runner) == sorted([*writes, "environment", "secret"])
    assert not _pushes(runner)
    github = sandbox.github
    names = {ruleset["name"] for ruleset in github.rulesets.values()}
    assert names == {APPROVAL["name"], PROCESS_RULESET["name"]}, github.rulesets
    assert github.allow_auto_merge
    assert github.variables["AGENT_BOT"] == SLUG
    boarded = []
    for args, env in github.calls[calls:]:
        if _board_env(env):
            assert env is not None and not {"GITHUB_TOKEN", "GH_CONFIG_DIR"} & set(env), env
            boarded.append(args)
        elif _person_call(args):
            assert env is not None, args
            assert not [name for name in IDENTITY_VARS if name in env], (args, env)
    assert boarded and all(
        "viewerCanUpdate" in args[-1] or args[:2] == ["project", "field-list"] for args in boarded
    ), boarded
    runner.log.clear()
    assert install(init, sandbox, "--confirm", runner=runner) == 0
    out = capfd.readouterr().out
    # A confirmed run prints each step when classified and again when performed.
    assert _post_merge(out) == [("unchanged", label) for label in POST_MERGE] * 2, out
    assert _non_reads(runner) == []


def test_merge_app_set(sandbox: Sandbox, capfd: pytest.CaptureFixture[str]) -> None:
    """Scenario: After the merge — `merge-app` sets the App's client id, the environment
    `auto-merge` deploying only from the default branch, and its key on standard input."""
    init = load_init()
    agent_app(sandbox)
    _merged(init, sandbox)
    runner = Runner(init, HOST, sandbox.github)
    capfd.readouterr()
    assert install(init, sandbox, "--confirm", runner=runner) == 0
    printed = capfd.readouterr()
    assert ("written", "merge-app") in _post_merge(printed.out), printed.out
    github = sandbox.github
    assert github.variables["AGENT_APP_CLIENT_ID"] == CLIENT_ID
    assert github.environments == {
        "auto-merge": {
            "policy": CUSTOM_BRANCHES,
            "branches": [github.default_branch],
            "secrets": {"AGENT_APP_KEY": KEY_TEXT},
        }
    }
    _secret_free(printed.out + printed.err)
    assert not [args for args, _ in github.calls if any(KEY_TEXT in arg for arg in args)]


def test_merge_app_unchanged(sandbox: Sandbox, capfd: pytest.CaptureFixture[str]) -> None:
    """Scenario: Upgrade with the steps done — the client id, the environment and its secret
    read as planned: `unchanged`, no write."""
    init = load_init()
    agent_app(sandbox)
    _merged(init, sandbox)
    _done_states(sandbox)
    runner = Runner(init, HOST, sandbox.github)
    capfd.readouterr()
    assert install(init, sandbox, "--confirm", runner=runner) == 0
    out = capfd.readouterr().out
    assert ("unchanged", "merge-app") in _post_merge(out), out
    assert _non_reads(runner) == []


def test_merge_app_other_branch_is_a_conflict(
    sandbox: Sandbox, capfd: pytest.CaptureFixture[str]
) -> None:
    """An environment `auto-merge` that also deploys from another branch is a `conflict`
    naming it: the key would reach that branch's workflows."""
    init = load_init()
    agent_app(sandbox)
    _merged(init, sandbox)
    _done_states(sandbox)
    sandbox.github.environments["auto-merge"]["branches"].append("release")
    runner = Runner(init, HOST, sandbox.github)
    capfd.readouterr()
    assert install(init, sandbox, "--confirm", runner=runner) == 2
    out = capfd.readouterr().out
    (line,) = [ln for ln in out.splitlines() if ln.startswith("conflict merge-app: ")]
    assert "release" in line, line
    assert _non_reads(runner) == []


def test_post_merge_protection_not_observed(
    sandbox: Sandbox, capfd: pytest.CaptureFixture[str]
) -> None:
    """Scenario: Quality not observed — no successful `agent-review / agent-review` run."""
    init = load_init()
    agent_app(sandbox)
    _merged(init, sandbox)
    sandbox.github.check_runs = [check_run("agent-process / quality")]
    runner = Runner(init, HOST, sandbox.github)
    capfd.readouterr()
    assert install(init, sandbox, "--confirm", runner=runner) == 2
    out = capfd.readouterr().out
    (line,) = [ln for ln in out.splitlines() if ln.startswith("conflict protection: ")]
    assert "agent-review / agent-review" in line, line
    assert _non_reads(runner) == []
    assert sandbox.github.rulesets == {} and not sandbox.github.allow_auto_merge


def test_post_merge_unreadable_before_the_merge_is_a_conflict(
    sandbox: Sandbox, capfd: pytest.CaptureFixture[str]
) -> None:
    """A failed read before the merge stays `conflict` and exits 2, never `after-merge`."""
    init = load_init()
    agent_app(sandbox)
    sandbox.github.faults["variable-list"] = "HTTP 502"
    runner = Runner(init, HOST, sandbox.github)
    assert install(init, sandbox, "--dry-run", runner=runner) == 2
    out = capfd.readouterr().out
    (line,) = [ln for ln in out.splitlines() if ln.startswith("conflict agent-variable: ")]
    assert "cannot read:" in line, line
    assert "after-merge agent-variable" not in out, out
