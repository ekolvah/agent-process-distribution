## Why

On Windows with Python 3.12, `agent-process init` and `app_token login` fail at random with
`ssl.SSLCertVerificationError: ... unable to get issuer certificate` on `api.github.com`. The
session-start token mint fails the same way.

Reproduction on 2026-12-07, Python 3.12.8 with OpenSSL 3.0.15, a default context and a TLS
handshake with `api.github.com`:

```
seed=0 default: FAIL unable to get issuer certificate | partial: ok
seed=1 default: ok                                    | partial: ok
seed=2 default: FAIL unable to get issuer certificate | partial: ok
seed=3 default: FAIL unable to get issuer certificate | partial: ok
seed=4 default: ok                                    | partial: ok
seed=5 default: FAIL unable to get issuer certificate | partial: ok
```

`seed` is `PYTHONHASHSEED`, and `partial` adds `ssl.VERIFY_X509_PARTIAL_CHAIN` to the
context's `verify_flags`.

Root cause: on Windows `load_default_certs` loads both the `ROOT` and the `CA` system stores.
`CA` holds a cross-signed "USERTrust ECC Certification Authority" issued by "AAA Certificate
Services", and that root is not in `ROOT`. `ROOT` holds the self-signed variant of the same
certificate. OpenSSL 3.0 picks one of the two by an order that depends on the hash seed. When it
picks the cross-signed one, the chain needs "AAA Certificate Services", which is missing. Without
the partial-chain flag a trusted certificate that is not self-signed does not end the chain.
Python 3.13 sets the flag by default.

## What Changes

- Every HTTPS request a skill script sends through `urllib` uses the default verifying context
  with `VERIFY_X509_PARTIAL_CHAIN` set. The two senders are `app_token._Http.call` (GitHub API)
  and `readings_setup.Client._call` (Grafana API). One helper builds the context.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `distribution`: a requirement on the TLS context of the skill scripts' HTTPS requests.

## Impact

- Added: `skills/agent-process/scripts/tls.py`, `tests/publisher/test_tls.py`.
- Edited: `skills/agent-process/scripts/app_token.py`, `skills/agent-process/scripts/readings_setup.py`,
  `tests/publisher/test_plugin.py` and `tests/publisher/test_start_change.py` (their list of the
  skill's scripts).
- Removed: nothing.
