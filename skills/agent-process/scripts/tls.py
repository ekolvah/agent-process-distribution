"""The HTTPS opener of the skill's scripts (change tls-verifies-a-partial-chain); not a command.
Python's default verifying context plus `VERIFY_X509_PARTIAL_CHAIN`, the default from Python
3.13: on 3.12 a trusted certificate that is not self-signed does not end a chain, and on Windows
the verification of `api.github.com` then fails or passes by `PYTHONHASHSEED`."""

from __future__ import annotations

import ssl
import urllib.request
from typing import Any


def context() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    ctx.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
    return ctx


def urlopen(request: urllib.request.Request) -> Any:
    return urllib.request.urlopen(request, timeout=60, context=context())
