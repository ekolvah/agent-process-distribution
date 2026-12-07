"""The TLS context of the skill scripts' HTTPS requests (change tls-verifies-a-partial-chain)."""

from __future__ import annotations

import io
import ssl
import urllib.request
from typing import Any, Callable

import pytest

from tests.publisher.delivery_fakes import load_script


def _github() -> None:
    load_script("app_token")._Http().call("GET", "/app", "jwt")


def _grafana() -> None:
    load_script("readings_setup").Client("https://grafana.example", "token")._call("GET", "/api")


@pytest.mark.parametrize("send", [_github, _grafana], ids=["app_token", "readings_setup"])
def test_request_verifies_a_partial_chain(
    send: Callable[[], None], monkeypatch: pytest.MonkeyPatch
) -> None:
    contexts: list[Any] = []

    def urlopen(request: urllib.request.Request, **kwargs: Any) -> io.BytesIO:
        contexts.append(kwargs.get("context"))
        return io.BytesIO(b"{}")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    send()
    [context] = contexts
    assert isinstance(context, ssl.SSLContext)
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname
    assert context.verify_flags & ssl.VERIFY_X509_PARTIAL_CHAIN
