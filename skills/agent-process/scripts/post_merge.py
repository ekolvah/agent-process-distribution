"""The post-merge steps of `init.py` (design D1-D6 of init-runs-post-merge-steps); not a
command. Once the installation PR reads `MERGED`, a confirmed run writes `protection`, then,
with the App installed on the repository, `agent-variable`, `approval-ruleset`, `auto-merge`
and `merge-app`; before the merge each `planned` one reads `after-merge`. Every call runs as the
person, without the session's identity variables (ADR 0050)."""

from __future__ import annotations

import functools
import json
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import activate_protection
import app_token
import manual
from set_status import identity_env
from steps import InstallError, Step

# The repository variable naming the one bot `agent-review` admits: the App's slug.
AGENT_BOT = "AGENT_BOT"
APPROVAL = Path(__file__).resolve().parent.parent / "templates" / "approval_ruleset.json"
# What `auto-merge.yml` mints the App's token from: its client id, and its key as the secret of
# an environment only the default branch deploys from (ADR 0051).
CLIENT_ID = "AGENT_APP_CLIENT_ID"
APP_KEY = "AGENT_APP_KEY"
MERGE_ENV = "auto-merge"
CUSTOM = {"protected_branches": False, "custom_branch_policies": True}


class _Gh:
    """`activate_protection`'s `Gh` over `manual.Target.gh`: a failed call raises, and a REST
    read is served once until the next `-X` write."""

    def __init__(self, t: manual.Target) -> None:
        self.t, self.reads = t, dict[tuple[str, ...], str]()

    def __call__(self, cmd: list[str]) -> str:
        key, read = tuple(cmd), cmd[1] == "api" and cmd[2] != "graphql" and "-X" not in cmd
        if read and key in self.reads:
            return self.reads[key]
        if "-X" in cmd:
            self.reads.clear()
        done = self.t.gh(*cmd[1:])
        if done.returncode != 0 or done.stdout is None:
            shown = " ".join(arg for arg in cmd if not arg.startswith("query="))
            raise RuntimeError(f"`{shown}` failed (rc={done.returncode}): {done.stderr}")
        if read:
            self.reads[key] = done.stdout
        return done.stdout


@dataclass
class _Run:
    t: manual.Target  # the person's
    gh: _Gh
    pr: int | None
    repository: dict[str, Any] | manual.Unreadable
    slug: str = ""
    app_id: str = ""


def steps(t: manual.Target, branch: str) -> list[Step]:
    """The post-merge steps in order; the App's among them only while its installation on
    the repository holds (the `agent-identity` row names why not)."""
    try:
        pr = _merged(t, branch)
    except manual.Unreadable as exc:
        raise InstallError(f"the merged installation PR: {exc}") from None
    run = _Run(t, _Gh(t), pr, manual._kept(lambda: _repository(t)))
    classifiers: list[tuple[str, Callable[[_Run], Step]]] = [("protection", _protection)]
    try:
        installed = manual.installation(t)
        run.slug, run.app_id = installed.slug, installed.app_id
    except (manual.NoAgentToken, manual.Unreadable):
        pass  # the `agent-identity` row prints the reason
    else:
        classifiers += [
            ("agent-variable", _variable),
            ("approval-ruleset", _approval),
            ("auto-merge", _auto_merge),
            ("merge-app", _merge_app),
        ]
    return [_classified(label, run, classify) for label, classify in classifiers]


def onboarding_gh(t: manual.Target, stack: ExitStack) -> tuple[manual.Read, str | None]:
    """The App's `gh` for the onboarding issue and PR, its token minted on the first write into
    a directory `stack` removes, and why the App cannot write them, or None (ADR 0050 D6)."""
    try:
        manual.installation(t)
        missing = None
    except manual.NoAgentToken as exc:
        missing = str(exc)
    except manual.Unreadable as exc:
        missing = f"cannot read: {exc}"

    @functools.cache
    def minted() -> Path:
        path = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        try:
            app_token.login(manual.commands(t), t.home, t.app, path)
        except (manual.NoAgentToken, manual.Unreadable) as exc:
            raise InstallError(f"the App's token for the onboarding PR: {exc}") from None
        return path

    def as_app(*args: str) -> subprocess.CompletedProcess[str]:
        return t.gh_write(*args, env={**identity_env(), "GH_CONFIG_DIR": str(minted())})

    return as_app, missing and f"{missing} -- install the App per {manual.IDENTITY_FIX}"


def _repository(t: manual.Target) -> dict[str, Any]:
    """`repos/<owner>/<name>`, one read for `protection` and `auto-merge`; `gh api`
    prints GitHub's error object on a 4xx, which names neither field."""
    data = manual._gh_read(t, "api", f"repos/{t.repo}")
    if (
        isinstance(data, dict)
        and isinstance(data.get("default_branch"), str)
        and "allow_auto_merge" in data
    ):
        return data
    raise manual.Unreadable(f"`gh api repos/{t.repo}` printed an unexpected shape: {data}")


def _protected(t: manual.Target, repo: dict[str, Any]) -> bool:
    """The default branch's rules require both process checks."""
    branch = repo["default_branch"]
    rules = manual._gh_read(t, "api", f"repos/{t.repo}/rules/branches/{branch}")
    try:
        if not isinstance(rules, list):
            raise TypeError
        required = set(activate_protection.required_contexts(rules))
    except (KeyError, TypeError):
        raise manual.Unreadable(f"the rules of {branch} read as {rules}") from None
    return set(activate_protection.contexts()) <= required


def _merged(t: manual.Target, branch: str) -> int | None:
    fields = ("--head", branch, "--state", "merged", "--json", "number")
    read = manual._gh_read(t, "pr", "list", "--repo", t.repo, *fields)
    try:
        return next((int(pull["number"]) for pull in read), None)
    except (KeyError, TypeError, ValueError):
        raise manual.Unreadable(f"`gh pr list` printed an unexpected shape: {read}") from None


def _classified(label: str, run: _Run, classify: Callable[[_Run], Step]) -> Step:
    """`classify`'s step, a failed read or a refusal as its `conflict`, and before the merge
    every `planned` step as `after-merge`."""
    try:
        step = classify(run)
    except activate_protection.Refusal as exc:
        step = Step(label, "conflict", str(exc))
    except (manual.Unreadable, RuntimeError) as exc:
        step = Step(label, "conflict", f"cannot read: {exc}")
    if run.pr is None and step.status == "planned":
        return Step(label, "after-merge", step.detail)
    if step.apply is not None:
        step.apply = _guarded(label, step.apply)
    return step


def _guarded(label: str, apply: Callable[[], bool]) -> Callable[[], bool]:
    def guarded() -> bool:
        try:
            return apply()
        except (manual.Unreadable, RuntimeError, activate_protection.Refusal) as exc:
            raise InstallError(f"{label}: {exc}") from None

    return guarded


def _checks() -> str:
    return " and ".join(activate_protection.contexts())


def _protection(run: _Run) -> Step:
    repository = manual._ok(run.repository)
    branch = repository["default_branch"]
    if _protected(run.t, repository):
        return Step("protection", "unchanged", f"the rules of {branch} require {_checks()}")
    if run.pr is None:
        detail = f"a ruleset requiring {_checks()} on {branch}, as observed on the merged PR"
        return Step("protection", "planned", detail)
    repo, branch, checks = activate_protection.preflight(run.gh, run.pr)
    want = activate_protection.desired(branch, checks)
    action, ruleset_id, _ = activate_protection.plan(run.gh, repo, want)
    if action == "unchanged":
        detail = f"ruleset {ruleset_id} is as planned, yet the rules of {branch} lack {_checks()}"
        return Step("protection", "conflict", detail)

    def apply() -> bool:
        written = activate_protection.write(run.gh, repo, ruleset_id, want)
        activate_protection.read_back(run.gh, repo, written, branch, checks)
        return True

    detail = f"{action} ruleset {want['name']!r} requiring {_checks()} on {branch}"
    return Step("protection", "planned", detail, apply)


def _variable(run: _Run) -> Step:
    repo, slug = run.t.repo, run.slug

    def named() -> bool:
        return manual._names(run.t, "variable").get(AGENT_BOT) == slug

    if named():
        return Step("agent-variable", "unchanged", f"{AGENT_BOT} is {slug} on {repo}")

    def apply() -> bool:
        run.gh(["gh", "variable", "set", AGENT_BOT, "--body", slug, "--repo", repo])
        if not named():
            raise InstallError(f"agent-variable: {AGENT_BOT} does not read {slug} on {repo}")
        return True

    return Step("agent-variable", "planned", f"set {AGENT_BOT} to {slug} on {repo}", apply)


def _approval(run: _Run) -> Step:
    want = json.loads(APPROVAL.read_text(encoding="utf-8"))
    action, ruleset_id, _ = activate_protection.plan(run.gh, run.t.repo, want)
    if action == "unchanged":
        return Step("approval-ruleset", "unchanged", f"ruleset {ruleset_id} {want['name']!r}")

    def apply() -> bool:
        activate_protection.write(run.gh, run.t.repo, ruleset_id, want)
        again, _, lines = activate_protection.plan(run.gh, run.t.repo, want)
        if again != "unchanged":
            raise InstallError(f"approval-ruleset reads back as {'; '.join(lines)}")
        return True

    return Step("approval-ruleset", "planned", f"{action} ruleset {want['name']!r}", apply)


def _auto_merge(run: _Run) -> Step:
    repo = run.t.repo
    if manual._ok(run.repository)["allow_auto_merge"] is True:
        return Step("auto-merge", "unchanged", f"{repo} allows auto-merge")

    def apply() -> bool:
        run.gh(["gh", "repo", "edit", repo, "--enable-auto-merge"])
        if _repository(run.t)["allow_auto_merge"] is not True:
            raise InstallError(f"auto-merge: {repo} reads allow_auto_merge false")
        return True

    return Step("auto-merge", "planned", f"allow auto-merge on {repo}", apply)


def _client_id(run: _Run) -> str:
    """The App's client id, read with its JWT."""
    bearer = app_token.jwt(run.t.app, run.app_id, app_token._key(run.t.home))
    try:
        data = run.t.app.http.call("GET", "/app", bearer)
    except app_token.HttpError as exc:
        raise manual.Unreadable(f"GET /app: {exc}") from None
    if not isinstance(data, dict) or not isinstance(data.get("client_id"), str):
        raise manual.Unreadable(f"GET /app printed an unexpected shape: {data}")
    return data["client_id"]


def _listed(run: _Run, endpoint: str, field: str) -> list[dict[str, Any]]:
    """A REST list of one page, or `Unreadable` when it holds more than that page."""
    data = json.loads(run.gh(["gh", "api", endpoint]))
    items = data.get(field) if isinstance(data, dict) else None
    if (
        not isinstance(items, list)
        or not all(isinstance(item, dict) and isinstance(item.get("name"), str) for item in items)
        or data.get("total_count") != len(items)
    ):
        raise manual.Unreadable(f"`gh api {endpoint}` printed an unexpected shape: {data}")
    return items


def _merge_state(run: _Run) -> tuple[str | None, Any, list[str], set[str]]:
    """The client id variable, the environment's branch policy (None without the
    environment), the branches it deploys from and its secret names."""
    repo, env = run.t.repo, f"repos/{run.t.repo}/environments/{MERGE_ENV}"
    variable = manual._names(run.t, "variable").get(CLIENT_ID)
    listed = _listed(run, f"repos/{repo}/environments", "environments")
    found = [e for e in listed if e["name"] == MERGE_ENV]
    if not found:
        return variable, None, [], set()
    policy = found[0].get("deployment_branch_policy")
    branches = []
    if policy == CUSTOM:
        listed = _listed(run, f"{env}/deployment-branch-policies", "branch_policies")
        branches = [item["name"] for item in listed]
    names = manual._gh_read(
        run.t, "secret", "list", "--env", MERGE_ENV, "--repo", repo, "--json", "name"
    )
    try:
        secrets = {str(item["name"]) for item in names}
    except (KeyError, TypeError):
        raise manual.Unreadable(f"`gh secret list --env` printed an unexpected shape: {names}")
    return variable, policy, branches, secrets


def _merge_app(run: _Run) -> Step:
    repo, branch = run.t.repo, manual._ok(run.repository)["default_branch"]
    client_id, env = _client_id(run), f"repos/{run.t.repo}/environments/{MERGE_ENV}"
    variable, policy, branches, secrets = _merge_state(run)
    others = [name for name in branches if name != branch]
    if others:
        detail = f"environment {MERGE_ENV} also deploys from {', '.join(others)}: its key would reach their workflows"
        return Step("merge-app", "conflict", detail)

    def done(state: tuple[str | None, Any, list[str], set[str]]) -> bool:
        variable, policy, branches, secrets = state
        return (
            variable == client_id
            and policy == CUSTOM
            and branches == [branch]
            and APP_KEY in secrets
        )

    summary = (
        f"{CLIENT_ID}, environment {MERGE_ENV} deploying from {branch} only, and its {APP_KEY}"
    )
    if done((variable, policy, branches, secrets)):
        return Step("merge-app", "unchanged", f"{summary} on {repo}")

    def apply() -> bool:
        if variable != client_id:
            run.gh(["gh", "variable", "set", CLIENT_ID, "--body", client_id, "--repo", repo])
        if policy != CUSTOM:
            flags = [
                f"deployment_branch_policy[{key}]={str(value).lower()}"
                for key, value in CUSTOM.items()
            ]
            run.gh(["gh", "api", "-X", "PUT", env, *[a for f in flags for a in ("-F", f)]])
        if branch not in branches:
            policies = f"{env}/deployment-branch-policies"
            run.gh(
                ["gh", "api", "-X", "POST", policies, "-f", f"name={branch}", "-f", "type=branch"]
            )
        if APP_KEY not in secrets:
            key = app_token._key(run.t.home).read_text(encoding="utf-8")
            # The key on standard input, never in argv; a failed write raises InstallError.
            run.t.gh_write("secret", "set", APP_KEY, "--env", MERGE_ENV, "--repo", repo, input=key)
        if not done(_merge_state(run)):
            raise InstallError(f"merge-app: {repo} does not read {summary}")
        return True

    return Step("merge-app", "planned", f"set {summary} on {repo}", apply)


if __name__ == "__main__":
    sys.exit("post_merge.py is imported by init.py; run `agent-process init`")
