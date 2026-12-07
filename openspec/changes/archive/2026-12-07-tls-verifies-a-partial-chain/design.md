## Context

The skill's scripts call two HTTPS APIs through `urllib.request.urlopen` without a context:
`app_token` (GitHub, the App's JWT and installation token) and `readings_setup` (Grafana).
`urlopen` then builds Python's default context. On Python 3.12 that context lacks
`VERIFY_X509_PARTIAL_CHAIN`, and on Windows the verification of `api.github.com` fails for some
values of `PYTHONHASHSEED` (proposal, **Why**). The `gh` CLI is not affected: it is Go and does
not use OpenSSL.

## Standard approach

- Python, `ssl.create_default_context`
  (https://docs.python.org/3/library/ssl.html#ssl.create_default_context): "Changed in version
  3.13: The context now uses VERIFY_X509_PARTIAL_CHAIN and VERIFY_X509_STRICT in its default
  verify flags."
- Python, `ssl.VERIFY_X509_PARTIAL_CHAIN`
  (https://docs.python.org/3/library/ssl.html#ssl.VERIFY_X509_PARTIAL_CHAIN): "Possible value for
  verify_flags. It instructs OpenSSL to accept intermediate CAs in the trust store to be treated
  as trust-anchors, in the same way as the self-signed root CA certificates."
- `urllib.request.urlopen(url, ..., context=None)` takes the context to use
  (https://docs.python.org/3/library/urllib.request.html#urllib.request.urlopen).

## Goals / Non-Goals

Goal: the scripts verify `api.github.com` on Python 3.12 whatever the hash seed. Non-goals:
`VERIFY_X509_STRICT`, the other half of the 3.13 default. It is not needed for this failure, and
it can reject certificates that verify today.

## Decisions

### D1: One helper, `tls.urlopen(request)`

`skills/agent-process/scripts/tls.py` holds `context()`, which returns
`ssl.create_default_context()` with the flag added, and `urlopen(request)`, which calls
`urllib.request.urlopen(request, timeout=60, context=context())`. Both senders call
`tls.urlopen`. The two senders already share the same timeout, so one call shape covers both.
The problem it closes is the observed failure in the proposal. The standard for the job is
Python's own default context; the helper adds only the flag that Python 3.13 adds.

Alternatives:
- `PYTHONHASHSEED=1` in the environment: it hides the seed dependence on one machine and fails
  on a machine whose store orders the certificates differently. A workaround (§V).
- `requires-python >= 3.13`: it moves every consumer machine to a new interpreter for one flag.
- `truststore` or `certifi`: a new dependency (§VII); `certifi` also drops the system store that
  corporate proxies rely on.

### D2: No ADR

The change restores Python 3.13's default on 3.12. It adds no architectural decision, so no ADR
is written or amended.

## Risks / Trade-offs

- With the flag, a certificate in the Windows `CA` store, not only in `ROOT`, can end a chain.
  That is the trust Python 3.13 already grants by default on the same machine.

## Migration / Rollback

None: no state or config changes. Rollback is the revert of the PR.
