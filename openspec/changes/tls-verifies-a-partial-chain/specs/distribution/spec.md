## ADDED Requirements

### Requirement: Skill scripts verify TLS to a trusted intermediate
Every HTTPS request a skill script sends through `urllib` SHALL pass a context from
`ssl.create_default_context()` with `ssl.VERIFY_X509_PARTIAL_CHAIN` added to its
`verify_flags`. The context SHALL keep certificate and hostname verification.

#### Scenario: GitHub API request
- **WHEN** `app_token` sends a request to the GitHub API
- **THEN** the context passed to `urlopen` requires a certificate, checks the hostname, and has `VERIFY_X509_PARTIAL_CHAIN` set

#### Scenario: Grafana API request
- **WHEN** `readings_setup`'s client sends a request to the Grafana API
- **THEN** the context passed to `urlopen` requires a certificate, checks the hostname, and has `VERIFY_X509_PARTIAL_CHAIN` set
