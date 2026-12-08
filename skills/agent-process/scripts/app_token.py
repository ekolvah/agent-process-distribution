#!/usr/bin/env python3
"""The GitHub App's installation token for a session (ADR 0050).

Usage: agent-process app_token login --dir <dir> | pre-bash | end

`login --dir` mints a token for the project's repository into `<dir>` (a `gh` config directory)
and prints `<dir>`; it mints nothing while `<dir>/refresh-after` has not passed. `pre-bash` (the
`PreToolUse` hook on `Bash`) re-mints the session directory's token once `refresh-after` passed,
under that directory's lock; it never blocks, a failure is exit 0 with `MARKER`. `end` (the
`SessionEnd` hook) removes the session directory. No key, JWT or token is ever printed.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Protocol

import manual
import tls
from set_status import identity_env

APP_ID_KEY = "agent-process.app-id"  # the git config key naming the App
KEY_FILE = "~/.claude/agent-process-app.pem"
# The write permissions the agent needs; `administration` it must not hold (ADR 0050).
APP_PERMISSIONS = ("contents", "issues", "pull_requests", "workflows", "actions")
REFRESH_MARGIN = 35 * 60  # more than `wait_for_pr`'s 30-minute default timeout
MARKER = "agent-process agent token not refreshed"
REFRESH_AFTER = "refresh-after"
STORED = "installation.json"
LOCK = "lock"
LOCK_STALE = 120  # seconds after which a lock is a dead holder's
API = "https://api.github.com"


class HttpError(Exception):
    """A GitHub API call that failed; `status` is 0 when no response came."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


class Openssl(Protocol):
    def sign(self, key: Path, data: bytes) -> bytes: ...


class Http(Protocol):
    def call(self, method: str, path: str, bearer: str, body: Any = None) -> Any: ...


class Commands(Protocol):
    def __call__(
        self, program: str, *args: str, env: dict[str, str] | None = None, input: str | None = None
    ) -> subprocess.CompletedProcess[str]: ...


@dataclass
class App:
    openssl: Openssl
    http: Http
    clock: Callable[[], float]


@dataclass
class Installation:
    app_id: str
    repo: str
    id: int
    slug: str
    client_id: str


class _Openssl:
    def sign(self, key: Path, data: bytes) -> bytes:
        done = subprocess.run(
            ["openssl", "dgst", "-sha256", "-sign", str(key)], input=data, capture_output=True
        )
        if done.returncode != 0:
            detail = done.stderr.decode("utf-8", "replace").strip().splitlines()
            raise manual.Unreadable(f"openssl dgst -sign: {detail[0] if detail else 'failed'}")
        return done.stdout


class _Http:
    def call(self, method: str, path: str, bearer: str, body: Any = None) -> Any:
        request = urllib.request.Request(
            API + path,
            method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={
                "Authorization": f"Bearer {bearer}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        try:
            with tls.urlopen(request) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as exc:
            lines = exc.read().decode("utf-8", "replace").strip().splitlines()
            first = lines[0] if lines else exc.reason
            raise HttpError(exc.code, f"{method} {path}: HTTP {exc.code}: {first}") from None
        except (OSError, ValueError) as exc:
            raise HttpError(0, f"{method} {path}: {exc}") from None


def github_app() -> App:
    """The App over the `openssl` binary, GitHub's API and the wall clock."""
    return App(_Openssl(), _Http(), time.time)


def _commands(
    program: str, *args: str, env: dict[str, str] | None = None, input: str | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [program, *args], text=True, capture_output=True, encoding="utf-8", env=env, input=input
    )


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _part(value: dict[str, Any]) -> str:
    return _b64url(json.dumps(value, separators=(",", ":")).encode())


def jwt(app: App, app_id: str, key: Path) -> str:
    """The App's RS256 JWT: issued 60 s back against clock drift, expiring within 10 minutes."""
    now = int(app.clock())
    signing = f"{_part({'alg': 'RS256', 'typ': 'JWT'})}.{_part({'iat': now - 60, 'exp': now + 540, 'iss': app_id})}"
    return f"{signing}.{_b64url(app.openssl.sign(key, signing.encode('ascii')))}"


def _key(home: Path) -> Path:
    key = home / KEY_FILE.removeprefix("~/")
    if not key.is_file():
        raise manual.NoAgentToken(f"no App private key at {KEY_FILE}")
    return key


def _stdout(done: subprocess.CompletedProcess[str]) -> str:
    return (done.stdout or "").strip() if done.returncode == 0 else ""


def installation(commands: Commands, home: Path, app: App) -> Installation:
    """The App's installation on the project's repository, read with its JWT, when it holds
    `APP_PERMISSIONS` and no `administration: write`. Otherwise raises `manual.NoAgentToken`
    with the reason, or `manual.Unreadable` when it cannot be read."""
    app_id = _stdout(commands("git", "config", "--get", APP_ID_KEY))
    if not app_id:
        raise manual.NoAgentToken(f"git config {APP_ID_KEY} is not set")
    key = _key(home)
    read = commands("gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner")
    repo = _stdout(read)
    if not repo:
        raise manual.Unreadable(f"the repository{manual._stderr(read)}")
    try:
        data = app.http.call("GET", f"/repos/{repo}/installation", jwt(app, app_id, key))
    except HttpError as exc:
        if exc.status == 401:
            raise manual.NoAgentToken(f"GitHub refused the App's JWT ({exc})") from None
        if exc.status == 404:
            raise manual.NoAgentToken(f"App not installed on {repo}") from None
        raise manual.Unreadable(str(exc)) from None
    permissions = data.get("permissions") or {}
    missing = [f"{name}: write" for name in APP_PERMISSIONS if permissions.get(name) != "write"]
    if missing:
        raise manual.NoAgentToken(f"the installation lacks {', '.join(missing)}")
    if permissions.get("administration") == "write":
        raise manual.NoAgentToken("the installation holds administration: write")
    slug, client_id = str(data["app_slug"]), str(data["client_id"])
    return Installation(app_id, repo, int(data["id"]), slug, client_id)


def _expiry(text: str) -> float:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


def _mint(commands: Commands, home: Path, app: App, directory: Path) -> None:
    """Mint the stored installation's token, narrowed to its repository, and log it into
    `directory`; `refresh-after` is written only once `gh` stored it."""
    stored = json.loads((directory / STORED).read_text(encoding="utf-8"))
    bearer = jwt(app, stored["app_id"], _key(home))
    body = {"repositories": [stored["repo"].split("/", 1)[1]]}
    try:
        data = app.http.call(
            "POST", f"/app/installations/{stored['id']}/access_tokens", bearer, body
        )
    except HttpError as exc:
        raise manual.Unreadable(str(exc)) from None
    env = {**identity_env(), "GH_CONFIG_DIR": str(directory)}
    done = commands(
        "gh", "auth", "login", "--with-token", "--insecure-storage", env=env, input=data["token"]
    )
    if done.returncode != 0:
        raise manual.Unreadable(f"gh auth login{manual._stderr(done)}")
    refresh = int(_expiry(data["expires_at"]) - REFRESH_MARGIN)
    (directory / REFRESH_AFTER).write_text(str(refresh), encoding="utf-8")


def refresh_after(directory: Path) -> int | None:
    """The time `directory`'s token is due for a refresh, or None when unreadable."""
    try:
        return int((directory / REFRESH_AFTER).read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def _due(directory: Path, now: float) -> bool:
    refresh = refresh_after(directory)
    return refresh is None or now >= refresh


def login(commands: Commands, home: Path, app: App, directory: Path) -> None:
    """Unless `directory`'s token is fresh, find the installation, store it in `directory`
    and log its token in there."""
    if not _due(directory, app.clock()):
        return
    found = installation(commands, home, app)
    directory.mkdir(parents=True, exist_ok=True)
    stored = {"app_id": found.app_id, "repo": found.repo, "id": found.id}
    (directory / STORED).write_text(json.dumps(stored), encoding="utf-8")
    _mint(commands, home, app, directory)


class _Lock:
    """An exclusive lock file in a directory; a lock older than `LOCK_STALE` is taken over."""

    def __init__(self, directory: Path) -> None:
        self.path = directory / LOCK

    def __enter__(self) -> None:
        while True:
            try:
                os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                return
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > LOCK_STALE:
                        self.path.unlink(missing_ok=True)
                except FileNotFoundError:
                    pass
                time.sleep(0.05)

    def __exit__(self, *_: object) -> None:
        self.path.unlink(missing_ok=True)


def session_dir(stdin: str | None) -> Path | None:
    """`${CLAUDE_PLUGIN_DATA}/agent-gh/<session_id>` of the hook's payload (`stdin`, else
    read from standard input), or None."""
    data = os.environ.get("CLAUDE_PLUGIN_DATA")
    try:
        payload = json.loads(sys.stdin.read() if stdin is None else stdin)
    except (OSError, ValueError):
        return None
    session = payload.get("session_id") if isinstance(payload, dict) else None
    if not data or not isinstance(session, str) or not session:
        return None
    return Path(data) / "agent-gh" / session


def _refresh(commands: Commands, home: Path, app: App, directory: Path) -> None:
    if not directory.is_dir() or not _due(directory, app.clock()):
        return
    try:
        with _Lock(directory):
            if _due(directory, app.clock()):
                _mint(commands, home, app, directory)
    except (manual.NoAgentToken, manual.Unreadable, OSError, KeyError, ValueError) as exc:
        text = f"{MARKER}: {exc}"
        print(
            json.dumps(
                {
                    "systemMessage": text,
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "additionalContext": text,
                    },
                }
            )
        )


def main(
    argv: list[str] | None = None,
    *,
    run: Commands = _commands,
    home: Path | None = None,
    app: App | None = None,
    stdin: str | None = None,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("login", "pre-bash", "end"))
    parser.add_argument("--dir", type=Path, help="login: the gh config directory to mint into")
    args = parser.parse_args(argv)
    home = Path.home() if home is None else home
    app = github_app() if app is None else app
    if args.command == "login":
        if args.dir is None:
            parser.error("login needs --dir")
        try:
            login(run, home, app, args.dir)
        except (manual.NoAgentToken, manual.Unreadable) as exc:
            print(f"app_token: {exc}", file=sys.stderr)
            return 1
        print(args.dir)
        return 0
    directory = session_dir(stdin)
    if directory is None:
        return 0
    if args.command == "end":
        try:
            shutil.rmtree(directory)
        except FileNotFoundError:
            pass
        except OSError as exc:
            print(f"app_token: {directory} not removed: {exc}", file=sys.stderr)
            return 1
    else:
        _refresh(run, home, app, directory)
    return 0


if __name__ == "__main__":
    sys.exit(main())
