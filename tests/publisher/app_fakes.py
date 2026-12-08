"""In-memory doubles of the GitHub App's boundaries (`app_token`'s `openssl` and HTTP Protocols)
and the commands it runs, with sentinel key and token strings."""

from __future__ import annotations

import base64
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

APP_ID = "424242"
REPO = "owner/repo"
SLUG = "agent-process-app"
INSTALLATION = 77
NOW = 1_800_000_000.0
KEY_TEXT = "-----BEGIN SENTINEL APP KEY-----"
CLIENT_ID = "Iv23sentinelclientid"
SIGNATURE = b"sentinel-signature-bytes"
TOKEN = "ghs_sentinel_installation_token"
PERSON_TOKEN = "gho_sentinel_person_token"
WRITE = {name: "write" for name in ("contents", "issues", "pull_requests", "workflows", "actions")}
Done = subprocess.CompletedProcess


def iso(seconds: float) -> str:
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


class FakeOpenssl:
    """`openssl dgst -sha256 -sign <key>`: records the key path and the signing input."""

    def __init__(self) -> None:
        self.signed: list[tuple[Path, bytes]] = []

    def sign(self, key: Path, data: bytes) -> bytes:
        self.signed.append((key, data))
        return SIGNATURE


class FakeHttp:
    """The GitHub REST API: the App (`GET /app`), its installation on `repo` and its token
    mint. `faults` maps a path
    to the exception its call raises; `delay` slows the mint; `expires` is its expiry."""

    def __init__(
        self,
        permissions: dict[str, str] | None = None,
        faults: dict[str, Exception] | None = None,
        expires: float = NOW + 3600,
        delay: float = 0.0,
        repo: str = REPO,
    ) -> None:
        self.repo = repo
        self.permissions = WRITE if permissions is None else permissions
        self.faults = faults or {}
        self.expires = expires
        self.delay = delay
        self.calls: list[tuple[str, str, str, Any]] = []
        self.lock = threading.Lock()

    def mints(self) -> int:
        return len([call for call in self.calls if call[0] == "POST"])

    def call(self, method: str, path: str, bearer: str, body: Any = None) -> Any:
        with self.lock:
            self.calls.append((method, path, bearer, body))
        if path in self.faults:
            raise self.faults[path]
        if (method, path) == ("GET", f"/repos/{self.repo}/installation"):
            return {"id": INSTALLATION, "app_slug": SLUG, "permissions": self.permissions}
        if (method, path) == ("GET", "/app"):
            return {"id": int(APP_ID), "slug": SLUG, "client_id": CLIENT_ID}
        assert (method, path) == ("POST", f"/app/installations/{INSTALLATION}/access_tokens")
        time.sleep(self.delay)
        return {"token": TOKEN, "expires_at": iso(self.expires), "permissions": self.permissions}


class FakeCommands:
    """`git` and `gh` as `app_token` runs them: the App ID `app_id`, the repository `REPO`, and
    `gh auth login`, answered `login`; every call is recorded with its env and input."""

    def __init__(self, app_id: str = APP_ID, login: Done | None = None) -> None:
        self.app_id = app_id
        self.login = login
        self.calls: list[tuple[tuple[str, ...], dict[str, str] | None, str | None]] = []

    def logins(self) -> list[tuple[tuple[str, ...], dict[str, str] | None, str | None]]:
        return [call for call in self.calls if call[0][:3] == ("gh", "auth", "login")]

    def __call__(
        self, program: str, *args: str, env: dict[str, str] | None = None, input: str | None = None
    ) -> Done:
        command = (program, *args)
        self.calls.append((command, env, input))
        if command == ("git", "config", "--get", "agent-process.app-id"):
            return Done(command, 0 if self.app_id else 1, f"{self.app_id}\n", "")
        if command == ("gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"):
            return Done(command, 0, f"{REPO}\n", "")
        assert command[:3] == ("gh", "auth", "login"), command
        return self.login or Done(command, 0, "", "")


def home_with_key(tmp_path: Path, key: bool = True) -> Path:
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True, exist_ok=True)
    if key:
        (home / ".claude" / "agent-process-app.pem").write_text(KEY_TEXT, encoding="utf-8")
    return home


def fake_app(module: Any, http: FakeHttp | None = None, now: float = NOW) -> Any:
    return module.App(FakeOpenssl(), http or FakeHttp(), lambda: now)
