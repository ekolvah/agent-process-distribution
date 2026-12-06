"""`app_token`: the GitHub App's installation token for a session (design D2–D4)."""

from __future__ import annotations

import base64
import json
import threading
from pathlib import Path
from typing import Any, Callable

import pytest

from tests.publisher.app_fakes import (
    APP_ID,
    INSTALLATION,
    KEY_TEXT,
    NOW,
    PERSON_TOKEN,
    REPO,
    SIGNATURE,
    SLUG,
    TOKEN,
    WRITE,
    Done,
    FakeCommands,
    FakeHttp,
    b64url,
)
from tests.publisher.app_fakes import fake_app as _app
from tests.publisher.app_fakes import home_with_key as _home
from tests.publisher.delivery_fakes import load_script


def _decoded(part: str) -> Any:
    return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))


def _session(tmp_path: Path, session: str = "s1") -> Path:
    return tmp_path / "data" / "agent-gh" / session


Hook = Callable[..., tuple[int, str]]


@pytest.fixture
def hook(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Hook:
    """`app_token <command>` as its hook runs it, with `session`'s id on stdin; its exit code
    and stdout."""
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(tmp_path / "data"))

    def run(command: str, commands: FakeCommands, app: Any, session: str = "s1") -> tuple[int, str]:
        payload = json.dumps({"session_id": session, "hook_event_name": "PreToolUse"})
        module = load_script("app_token")
        code = module.main([command], run=commands, home=_home(tmp_path), app=app, stdin=payload)
        return code, capsys.readouterr().out

    return run


def _logged_in(module: Any, tmp_path: Path, http: FakeHttp | None = None) -> Path:
    """A session directory logged in at `NOW` with `http`'s expiry."""
    directory = _session(tmp_path)
    module.login(FakeCommands(), _home(tmp_path), _app(module, http), directory)
    return directory


def test_jwt_claims(tmp_path: Path) -> None:
    """Design D3: RS256, issued 60 s back, expiring within 10 minutes, issued by the App ID."""
    module = load_script("app_token")
    app = _app(module)
    key = _home(tmp_path) / ".claude" / "agent-process-app.pem"
    header, claims, signature = module.jwt(app, APP_ID, key).split(".")
    assert _decoded(header) == {"alg": "RS256", "typ": "JWT"}
    payload = _decoded(claims)
    assert payload["iat"] == NOW - 60, payload
    assert NOW < payload["exp"] <= NOW + 600, payload
    assert str(payload["iss"]) == APP_ID, payload
    assert signature == b64url(SIGNATURE)
    assert app.openssl.signed == [(key, f"{header}.{claims}".encode("ascii"))]


def _without(name: str) -> dict[str, str]:
    return {key: value for key, value in WRITE.items() if key != name}


@pytest.mark.parametrize(
    ("commands", "key", "http", "reason"),
    [
        pytest.param(
            FakeCommands(app_id=""),
            True,
            FakeHttp(),
            "git config agent-process.app-id is not set",
            id="app-id-unset",
        ),
        pytest.param(
            FakeCommands(), False, FakeHttp(), "~/.claude/agent-process-app.pem", id="key-missing"
        ),
        pytest.param(FakeCommands(), True, "refused", "refused the App's JWT", id="jwt-refused"),
        pytest.param(
            FakeCommands(), True, "absent", f"App not installed on {REPO}", id="not-installed"
        ),
        *[
            pytest.param(FakeCommands(), True, FakeHttp(_without(name)), f"{name}: write", id=name)
            for name in WRITE
        ],
        pytest.param(
            FakeCommands(),
            True,
            FakeHttp({**WRITE, "contents": "read"}),
            "contents: write",
            id="contents-read",
        ),
        pytest.param(
            FakeCommands(),
            True,
            FakeHttp({**WRITE, "administration": "write"}),
            "administration: write",
            id="administration",
        ),
    ],
)
def test_installation_reasons(
    tmp_path: Path, commands: FakeCommands, key: bool, http: FakeHttp | str, reason: str
) -> None:
    """Design D2: each way the installation fails the agent is a reason, read without a mint."""
    module = load_script("app_token")
    path = f"/repos/{REPO}/installation"
    if http == "refused":
        http = FakeHttp(faults={path: module.HttpError(401, f"GET {path}: HTTP 401")})
    elif http == "absent":
        http = FakeHttp(faults={path: module.HttpError(404, f"GET {path}: HTTP 404")})
    assert isinstance(http, FakeHttp)
    assert tuple(module.APP_PERMISSIONS) == tuple(WRITE)
    with pytest.raises(module.manual.NoAgentToken) as raised:
        module.installation(commands, _home(tmp_path, key), _app(module, http))
    assert reason in str(raised.value), raised.value
    assert http.mints() == 0


def test_installation_holds(tmp_path: Path) -> None:
    """Design D2: the installation's id, slug and permissions, read with the App's JWT."""
    module = load_script("app_token")
    found = module.installation(FakeCommands(), _home(tmp_path), _app(module))
    assert (found.app_id, found.repo, found.id, found.slug) == (APP_ID, REPO, INSTALLATION, SLUG)


def test_login_clears_identity_vars(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Scenario: Token taken — `gh auth login` stores the token in the session directory, with
    no identity variable of the caller in its environment."""
    module = load_script("app_token")
    monkeypatch.setenv("GH_TOKEN", PERSON_TOKEN)
    monkeypatch.setenv("GITHUB_TOKEN", PERSON_TOKEN)
    monkeypatch.setenv("GH_CONFIG_DIR", str(tmp_path / "elsewhere"))
    directory = _session(tmp_path)
    commands = FakeCommands()
    module.login(commands, _home(tmp_path), _app(module), directory)
    [(command, env, token)] = commands.logins()
    assert command == ("gh", "auth", "login", "--with-token", "--insecure-storage"), command
    assert token == TOKEN
    assert env is not None
    assert "GH_TOKEN" not in env and "GITHUB_TOKEN" not in env, sorted(env)
    assert env["GH_CONFIG_DIR"] == str(directory)


def test_login_writes_the_named_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Design D3, D9: `login --dir` mints into the directory it names and prints it; a second
    login before `refresh-after` mints nothing."""
    module = load_script("app_token")
    directory = tmp_path / "delivery"
    http = FakeHttp()
    commands = FakeCommands()
    for _ in range(2):
        code = module.main(
            ["login", "--dir", str(directory)],
            run=commands,
            home=_home(tmp_path),
            app=_app(module, http),
        )
        assert code == 0
        assert capsys.readouterr().out.strip() == str(directory)
    assert http.mints() == 1
    assert len(commands.logins()) == 1
    assert (directory / "refresh-after").read_text(encoding="utf-8").strip() == str(
        int(NOW + 3600 - 35 * 60)
    )


def _due(module: Any, tmp_path: Path, left: int) -> tuple[FakeHttp, FakeCommands, Any]:
    """A session logged in at `NOW`, its token expiring at `NOW + 3600`, and the doubles of a
    `pre-bash` call `left` seconds before that expiry."""
    _logged_in(module, tmp_path)
    http = FakeHttp(expires=NOW + 7200)
    return http, FakeCommands(), _app(module, http, NOW + 3600 - left)


@pytest.mark.parametrize("left", [35 * 60, 34 * 60, 0], ids=["35min", "34min", "expired"])
def test_refresh_mints_near_expiry(
    tmp_path: Path,
    hook: Hook,
    left: int,
) -> None:
    """Scenario: Token near expiry — one sign and one mint, logged into the same directory."""
    module = load_script("app_token")
    http, commands, app = _due(module, tmp_path, left)
    code, out = hook("pre-bash", commands, app)
    assert (code, out) == (0, "")
    assert [call[0] for call in http.calls] == ["POST"]
    assert len(app.openssl.signed) == 1
    [(_, env, token)] = commands.logins()
    assert token == TOKEN and env is not None and env["GH_CONFIG_DIR"] == str(_session(tmp_path))
    refresh_after = (_session(tmp_path) / "refresh-after").read_text(encoding="utf-8").strip()
    assert refresh_after == str(int(NOW + 7200 - 35 * 60))


@pytest.mark.parametrize("left", [35 * 60 + 1, 59 * 60], ids=["35min+1s", "59min"])
def test_refresh_skips_a_fresh_token(
    tmp_path: Path,
    hook: Hook,
    left: int,
) -> None:
    """Scenario: Token fresh — no sign, no request, no output."""
    module = load_script("app_token")
    http, commands, app = _due(module, tmp_path, left)
    code, out = hook("pre-bash", commands, app)
    assert (code, out) == (0, "")
    assert (http.calls, app.openssl.signed, commands.calls) == ([], [], [])


def test_refresh_failure_does_not_block(tmp_path: Path, hook: Hook) -> None:
    """Scenario: Refresh fails — exit 0 and the marker with the reason; the next call retries."""
    module = load_script("app_token")
    _logged_in(module, tmp_path)
    before = (_session(tmp_path) / "refresh-after").read_text(encoding="utf-8")
    path = f"/app/installations/{INSTALLATION}/access_tokens"
    http = FakeHttp(faults={path: module.HttpError(502, f"POST {path}: HTTP 502: Bad Gateway")})
    app = _app(module, http, NOW + 3600)
    code, out = hook("pre-bash", FakeCommands(), app)
    assert code == 0
    output = json.loads(out)
    texts = [output["systemMessage"], output["hookSpecificOutput"]["additionalContext"]]
    assert output["hookSpecificOutput"]["hookEventName"] == "PreToolUse"
    for text in texts:
        assert module.MARKER in text and "HTTP 502" in text, text
    assert "permissionDecision" not in output["hookSpecificOutput"]
    assert (_session(tmp_path) / "refresh-after").read_text(encoding="utf-8") == before


def test_parallel_refresh_mints_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Design D4: parallel `pre-bash` calls of one session take its directory's lock and
    re-check `refresh-after` inside it, so one mints."""
    module = load_script("app_token")
    _logged_in(module, tmp_path)
    http = FakeHttp(expires=NOW + 7200, delay=0.5)
    app = _app(module, http, NOW + 3600)
    home = _home(tmp_path)
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(tmp_path / "data"))
    payload = json.dumps({"session_id": "s1"})
    codes: list[int] = []

    def call() -> None:
        codes.append(
            module.main(["pre-bash"], run=FakeCommands(), home=home, app=app, stdin=payload)
        )

    threads = [threading.Thread(target=call) for _ in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert codes == [0, 0, 0]
    assert http.mints() == 1


def test_refresh_skips_a_session_without_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    hook: Hook,
) -> None:
    """Design D4: a session that logged in nothing (no block, no App) pays no read."""
    module = load_script("app_token")
    _logged_in(module, tmp_path)
    http = FakeHttp()
    app = _app(module, http, NOW + 7200)
    commands = FakeCommands()
    code, out = hook("pre-bash", commands, app, "s2")
    assert (code, out) == (0, "")
    monkeypatch.delenv("CLAUDE_PLUGIN_DATA")
    code = module.main(
        ["pre-bash"],
        run=commands,
        home=_home(tmp_path),
        app=app,
        stdin=json.dumps({"session_id": "s1"}),
    )
    assert (code, capsys.readouterr().out) == (0, "")
    assert (http.calls, app.openssl.signed, commands.calls) == ([], [], [])


def test_session_end_removes_its_directory(tmp_path: Path, hook: Hook) -> None:
    """Scenario: Session ends — its own directory goes, another session's stays."""
    module = load_script("app_token")
    for session in ("s1", "s2"):
        module.login(FakeCommands(), _home(tmp_path), _app(module), _session(tmp_path, session))
    code, out = hook("end", FakeCommands(), _app(module))
    assert (code, out) == (0, "")
    assert not _session(tmp_path, "s1").exists()
    assert (_session(tmp_path, "s2") / "refresh-after").is_file()


def test_credentials_stay_out_of_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    hook: Hook,
) -> None:
    """Scenario: Credentials in play — no key, JWT or token in any output of login or refresh,
    succeeding or failing."""
    module = load_script("app_token")
    texts: list[str] = []
    login = ["login", "--dir", str(_session(tmp_path))]
    refused = Done((), 1, "", "error validating token\n")
    for commands in (FakeCommands(), FakeCommands(login=refused)):
        (_session(tmp_path) / "refresh-after").unlink(missing_ok=True)
        module.main(login, run=commands, home=_home(tmp_path), app=_app(module))
        texts.append(str(capsys.readouterr()))
    path = f"/app/installations/{INSTALLATION}/access_tokens"
    failing = FakeHttp(faults={path: module.HttpError(500, f"POST {path}: HTTP 500")})
    for http in (FakeHttp(expires=NOW + 7200), failing):
        (_session(tmp_path) / "refresh-after").write_text(str(int(NOW)), encoding="utf-8")
        _, out = hook("pre-bash", FakeCommands(), _app(module, http, NOW + 1))
        texts.append(out + str(capsys.readouterr()))
    assert "HTTP 500" in texts[-1] and "error validating token" in texts[1], texts
    jwt = module.jwt(_app(module), APP_ID, _home(tmp_path) / ".claude" / "agent-process-app.pem")
    for text in texts:
        for secret in (KEY_TEXT, TOKEN, jwt, b64url(SIGNATURE)):
            assert secret not in text, text
