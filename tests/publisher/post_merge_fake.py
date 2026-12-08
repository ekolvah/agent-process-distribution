"""The post-merge endpoints of the installer tests' `FakeGitHub` (change
init-runs-post-merge-steps): auto-merge, the PR read and body edit, the
`activate_protection` preflight, rulesets and check runs; the environments, their branch
policies and secrets of `merge-app` (change auto-merge-every-pr)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from tests.publisher import init_harness as h


class PostMergeGitHub:
    """Mixed into `init_harness.FakeGitHub`, whose state these handlers read and change."""

    allow_auto_merge: bool
    callers: bool
    check_runs: list[dict[str, Any]]
    default_branch: str
    environments: dict[str, dict[str, Any]]
    pulls: list[dict[str, Any]]
    rulesets: dict[int, dict[str, Any]]

    def _post_merge(
        self, args: list[str], input: str | None = None
    ) -> subprocess.CompletedProcess[str] | None:
        """The calls of the post-merge steps (change init-runs-post-merge-steps), else None."""
        graphql = args[:2] == ["api", "graphql"]
        if args[0] == "secret" and "--env" in args:
            return self._environment_secret(args, input)
        if args[:2] == ["repo", "edit"]:
            handler = self._auto_merge
        elif args[:2] in (["pr", "view"], ["pr", "edit"]):
            handler = self._pull
        elif graphql and "nameWithOwner" in args[-1]:
            handler = self._callers
        elif args[0] == "api" and not graphql and not self._legacy_read(args):
            return self._rest(args)
        else:
            return None
        return handler(args)

    def _auto_merge(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        assert args[2:] == [f"{h.OWNER}/{h.REPO_NAME}", "--enable-auto-merge"], args
        self.allow_auto_merge = True
        return h._done(args)

    def _environment_secret(
        self, args: list[str], input: str | None
    ) -> subprocess.CompletedProcess[str]:
        """`gh secret list --env E --repo R --json name` and `gh secret set NAME --env E --repo R`,
        the value on standard input; GitHub has no secrets of an environment that does not exist."""
        repo = f"{h.OWNER}/{h.REPO_NAME}"
        if args[1] == "list":
            assert args[2] == "--env" and args[4:] == ["--repo", repo, "--json", "name"], args
            names = sorted(self.environments[args[3]]["secrets"])
            return h._done(args, [{"name": name} for name in names])
        assert args[1] == "set" and args[3] == "--env" and args[5:] == ["--repo", repo], args
        assert input is not None, args
        self.environments[args[4]]["secrets"][args[2]] = input
        return h._done(args, out=f"Set Actions secret {args[2]} for {args[4]}\n")

    def _environment(
        self, args: list[str], method: str, name: str, rest: str
    ) -> subprocess.CompletedProcess[str]:
        """`PUT environments/<name>` with custom branch policies, and the GET and POST of its
        `deployment-branch-policies`, as the REST API serves them."""
        custom = {"protected_branches": False, "custom_branch_policies": True}
        if (method, rest) == ("PUT", ""):
            fields = [arg for arg in args[args.index("-X") + 3 :] if arg != "-F"]
            assert fields == [
                "deployment_branch_policy[protected_branches]=false",
                "deployment_branch_policy[custom_branch_policies]=true",
            ], args
            environment: dict[str, Any] = {"policy": None, "branches": [], "secrets": {}}
            self.environments.setdefault(name, environment)["policy"] = custom
            return h._done(args, {"name": name, "deployment_branch_policy": custom})
        assert rest == "deployment-branch-policies", args
        environment = self.environments[name]
        if method == "GET":
            branches = environment["branches"]
            policies = [{"id": i, "name": b, "type": "branch"} for i, b in enumerate(branches)]
            return h._done(args, {"total_count": len(policies), "branch_policies": policies})
        assert method == "POST" and environment["policy"] == custom, (args, environment)
        assert args[-4:] == ["-f", f"name={self.default_branch}", "-f", "type=branch"], args
        environment["branches"].append(self.default_branch)
        return h._done(args, {"name": self.default_branch, "type": "branch"})

    def _pull(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        """`gh pr view <N> --json headRefOid,baseRefName` and `gh pr edit <N> --repo R --body B`."""
        (pull,) = [p for p in self.pulls if p["number"] == int(args[2])]
        if args[1] == "view":
            assert args[3:] == ["--json", "headRefOid,baseRefName"], args
            return h._done(args, {"headRefOid": h.HEAD_SHA, "baseRefName": pull["base"]})
        assert args[3:6] == ["--repo", f"{h.OWNER}/{h.REPO_NAME}", "--body"] and len(args) == 7, (
            args
        )
        pull["body"] = args[6]
        return h._done(args, out=pull["url"] + "\n")

    def _callers(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        """The preflight read of `activate_protection`: both process callers on the default branch."""
        blob = {"__typename": "Blob"} if self.callers else None
        read = {
            "nameWithOwner": f"{h.OWNER}/{h.REPO_NAME}",
            "defaultBranchRef": {"name": self.default_branch},
        }
        return h._done(args, {"data": {"repository": {**read, "object": blob, "review": blob}}})

    def _legacy_read(self, args: list[str]) -> bool:
        """`repos/<owner>/<name>` and its default branch's rules, which `_repo_read` serves."""
        repo = f"repos/{h.OWNER}/{h.REPO_NAME}"
        return args in (["api", repo], ["api", f"{repo}/rules/branches/{self.default_branch}"])

    def _rest(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        """The rulesets and check runs endpoints."""
        repo = f"repos/{h.OWNER}/{h.REPO_NAME}"
        method, endpoint = "GET", next(arg for arg in args[1:] if not arg.startswith("-"))
        if "-X" in args:
            method, endpoint = args[args.index("-X") + 1 : args.index("-X") + 3]
        if (method, endpoint) == ("GET", f"{repo}/rulesets"):
            assert "--paginate" in args and "--slurp" in args, args
            keys = ("id", "name", "source_type")
            return h._done(args, [[{key: r[key] for key in keys} for r in self.rulesets.values()]])
        if method in {"POST", "PUT"} and endpoint.startswith(f"{repo}/rulesets"):
            body = json.loads(Path(args[args.index("--input") + 1]).read_text(encoding="utf-8"))
            ruleset_id = (
                int(endpoint.rsplit("/", 1)[1]) if method == "PUT" else 1000 + len(self.rulesets)
            )
            self.rulesets[ruleset_id] = {**body, "id": ruleset_id, "source_type": "Repository"}
            return h._done(args, self.rulesets[ruleset_id])
        if method == "GET" and endpoint.startswith(f"{repo}/rulesets/"):
            return h._done(args, self.rulesets[int(endpoint.rsplit("/", 1)[1])])
        if (method, endpoint) == ("GET", f"{repo}/environments"):
            listed = [
                {"name": name, "deployment_branch_policy": environment["policy"]}
                for name, environment in self.environments.items()
            ]
            return h._done(args, {"total_count": len(listed), "environments": listed})
        if endpoint.startswith(f"{repo}/environments/"):
            name, _, rest = endpoint.removeprefix(f"{repo}/environments/").partition("/")
            return self._environment(args, method, name, rest)
        prefix = f"{repo}/commits/{h.HEAD_SHA}/check-runs?check_name="
        if method == "GET" and endpoint.startswith(prefix):
            runs = [
                run
                for run in self.check_runs
                if run["name"] == unquote(endpoint.removeprefix(prefix))
            ]
            return h._done(args, {"total_count": len(runs), "check_runs": runs})
        raise AssertionError(f"unexpected gh api call: {args}")
