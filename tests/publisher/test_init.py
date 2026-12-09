"""The local installer lifecycle (change v2-2g-b-local-installer-lifecycle, design D6).

Tests drive the transitions — preview, release selection, write, interruption, retry,
conflict — against real `git` and a local bare repository whose tag `v{CURRENT}` carries this
tree's `skills/agent-process/` and whose tag `v{OTHER}` carries a recording stub `init.py`.
The runner is the process boundary: it logs every command, emulates `npx` (writing the
observed OpenSpec file set) and runs everything else for real. The module is imported inside the tests so that a missing
symbol fails its own test body.

`gh` never reaches GitHub: the runner hands it to `FakeGitHub` (change
v2-2g-c-project-provisioning, design D6), which answers the two reads in their observed
shapes and applies `project copy` and `project link` to its own Projects.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.publisher.app_fakes import KEY_TEXT
from tests.publisher.init_harness import (
    BRANCH,
    CURRENT,
    HOST,
    OTHER,
    ROOT,
    Runner,
    Sandbox,
    agent_app,
    commit_seed,
    consumer_repo,
    git,
    home_baseline,
    install,
    load_init,
    relative,
    snapshot,
    transitions,
)
from tests.publisher.init_reads import AFTER_MERGE, LABELS


def _home(sb: Sandbox) -> dict[str, Any]:
    """`home_baseline` and the App's key the sandbox holds (Install's Prepare)."""
    return home_baseline(sb) | {
        str(sb.home / ".claude" / "agent-process-app.pem"): KEY_TEXT.encode()
    }


def test_fixture_tags_carry_releases(process_repo: Path) -> None:
    released = git("show", f"v{CURRENT}:skills/agent-process/SKILL.md", cwd=process_repo)
    assert released.startswith("---\nname: agent-process")
    stub = git("show", f"v{OTHER}:skills/agent-process/scripts/init.py", cwd=process_repo)
    assert f"stub-release v{OTHER}" in stub


# --- the lifecycle table ----------------------------------------------------------------


@pytest.mark.parametrize("platform", ["win32", "linux"])
@pytest.mark.parametrize("mode", ["dry-run", "confirm", "retry"])
@pytest.mark.parametrize("scenario", ["fresh", "same-version", "upgrade"])
def test_lifecycle(
    sandbox: Sandbox, capfd: pytest.CaptureFixture[str], scenario: str, mode: str, platform: str
) -> None:
    init = load_init()
    home = snapshot(sandbox.home)
    if scenario != "fresh":
        assert install(init, sandbox, "--confirm", platform=platform) == 0
    if mode == "retry":
        version = OTHER if scenario == "upgrade" else CURRENT
        assert install(init, sandbox, "--confirm", "--version", version, platform=platform) == 0
    capfd.readouterr()
    before = snapshot(sandbox.root, sandbox.home)
    version = ["--version", OTHER] if scenario == "upgrade" else []
    flag = "--dry-run" if mode == "dry-run" else "--confirm"
    code = install(init, sandbox, flag, *version, platform=platform)
    out = capfd.readouterr().out
    after = snapshot(sandbox.root, sandbox.home)
    assert code == 0, out
    assert out.splitlines()[0] == f"repository: {sandbox.repo}"
    seen = transitions(out)
    assert snapshot(sandbox.home) == home
    if scenario == "upgrade":
        assert f"stub-release v{OTHER}" in out
        argv = json.loads(next(ln for ln in out.splitlines() if ln.startswith("argv "))[5:])
        assert flag in argv and "--selected-release" in argv
        assert seen == ({} if mode == "dry-run" else {"hand-off": "planned"})
        assert after == before
        return
    if scenario == "fresh" and mode != "retry":
        expected = "planned" if mode == "dry-run" else "written"
    else:
        expected = "unchanged"
    assert seen == dict.fromkeys(LABELS, expected) | AFTER_MERGE, out
    if expected != "written":
        assert after == before


def test_other_version_dry_run_leaves_no_state(
    sandbox: Sandbox,
    tmp_path: Path,
    capfd: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    init = load_init()
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    monkeypatch.setenv("STUB_EXIT", "3")
    before = snapshot(sandbox.root, sandbox.home)
    code = install(init, sandbox, "--dry-run", "--version", OTHER)
    out = capfd.readouterr().out
    assert code == 3
    assert f"stub-release v{OTHER}" in out
    lines = out.splitlines()
    argv = json.loads(next(ln for ln in lines if ln.startswith("argv "))[5:])
    assert argv == ["--dry-run", "--version", OTHER, "--selected-release"]
    assert f"cwd {sandbox.root}" in lines
    assert snapshot(sandbox.root, sandbox.home) == before
    assert list(scratch.iterdir()) == []


def test_confirm_selects_release_before_composing(
    sandbox: Sandbox, capfd: pytest.CaptureFixture[str]
) -> None:
    init = load_init()
    runner = Runner(init, HOST, sandbox.github)
    code = install(init, sandbox, "--confirm", "--version", OTHER, runner=runner)
    out = capfd.readouterr().out
    assert code == 0, out
    ran = Path(next(line[5:] for line in out.splitlines() if line.startswith("file ")))
    assert Path(os.path.realpath(sandbox.home)) not in Path(os.path.realpath(ran)).parents
    assert not ran.parents[3].exists()
    assert snapshot(sandbox.home) == _home(sandbox)
    handoff = next(i for i, cmd in enumerate(runner.log) if cmd[0] == sys.executable)
    assert any("clone" in cmd for cmd in runner.log[:handoff])
    assert not any(Path(cmd[0]).name.lower().startswith("npx") for cmd in runner.log)
    assert snapshot(sandbox.root) == {}


def test_confirm_leaves_the_user_profile_alone(sandbox: Sandbox) -> None:
    """Scenario: Confirmed install of the running release — the user profile is untouched."""
    init = load_init()
    before = snapshot(sandbox.home)
    assert install(init, sandbox, "--confirm") == 0
    assert snapshot(sandbox.home) == before


def test_openspec_tools_are_claude_only(sandbox: Sandbox) -> None:
    """Scenario: Fresh repository — OpenSpec writes the Claude Code tool files only."""
    init = load_init()
    runner = Runner(init, HOST, sandbox.github)
    assert install(init, sandbox, "--confirm", runner=runner) == 0
    npx = [cmd for cmd in runner.log if Path(cmd[0]).name.lower().startswith("npx")]
    openspec = next(cmd for cmd in npx if "init" in cmd)
    assert openspec[openspec.index("--tools") + 1] == "claude"
    assert not [rel for rel in init.OPENSPEC_OUTPUT if rel.startswith(".agents/")]


def test_user_skill_path_is_left_alone(sandbox: Sandbox) -> None:
    """Scenario: Target the installer does not own — a directory at the former Codex skill
    link is the person's: a confirmed run succeeds and leaves it byte-identical."""
    init = load_init()
    sandbox.link.mkdir(parents=True)
    (sandbox.link / "SKILL.md").write_text("mine\n", encoding="utf-8")
    before = snapshot(sandbox.link)

    assert install(init, sandbox, "--confirm") == 0

    assert snapshot(sandbox.link) == before


# --- interruption and retry -------------------------------------------------------------


class Interrupted(Exception):
    pass


def _final(sb: Sandbox) -> dict[str, Any]:
    return {
        "root": relative(snapshot(sb.root), sb.root),
        "github": sb.github.state(),
        "origin": git("for-each-ref", "--format=%(refname)", cwd=sb.origin).splitlines(),
        "tree": git("rev-parse", f"{BRANCH}^{{tree}}", cwd=sb.origin),
        "ahead": git("rev-list", "--count", f"main..{BRANCH}", cwd=sb.origin),
    }


def test_retry_after_each_write(
    tmp_path: Path,
    process_repo: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    init = load_init()
    monkeypatch.setenv("AGENT_PROCESS_REPOSITORY", str(process_repo))

    def fresh_sandbox(name: str) -> Sandbox:
        base = tmp_path / name
        sb = Sandbox(base / "consumer", base / "home", process_repo, base / "other")
        for path in (sb.root, sb.home, sb.other):
            path.mkdir(parents=True)
        monkeypatch.setenv("HOME", str(sb.home))
        monkeypatch.setenv("USERPROFILE", str(sb.home))
        consumer_repo(sb)
        agent_app(sb)
        return sb

    reference = fresh_sandbox("reference")
    labels: list[str] = []
    assert install(init, reference, "--confirm", on_write=labels.append) == 0
    expected = _final(reference)
    assert labels, "an uninterrupted run reports its writes"

    for label in labels:
        sb = fresh_sandbox(f"at-{label}")
        runner = Runner(init, HOST, sb.github)

        def interrupt(seen: str, at: str = label) -> None:
            if seen == at:
                raise Interrupted(at)

        with pytest.raises(Interrupted):
            install(init, sb, "--confirm", runner=runner, on_write=interrupt)
        capfd.readouterr()
        assert install(init, sb, "--confirm", runner=runner) == 0
        out = capfd.readouterr().out
        assert transitions(out)[label] == "unchanged", (label, out)
        assert _final(sb) == expected, label
        keys = runner.state_changing()
        assert len(keys) == len(set(keys)), (label, keys)


# --- rendering and arguments ------------------------------------------------------------


def test_caller_inputs() -> None:
    """The caller passes no command: the quality commands are the repository's declaration
    (declare-quality-with-first-tests D2)."""
    init = load_init()
    text = init.render_workflow(CURRENT)
    assert text.splitlines()[0] == "# agent-process:managed"
    workflow = yaml.safe_load(text)
    assert list(workflow["jobs"]) == ["agent-process"]
    job = workflow["jobs"]["agent-process"]
    assert job["uses"] == (
        f"ekolvah/agent-process-distribution/.github/workflows/quality.yml@v{CURRENT}"
    )
    assert "with" not in job


_LEVELS = {"none": 0, "read": 1, "write": 2}


def test_review_caller_render() -> None:
    init = load_init()
    text = init._template("agent-review.yml", version=CURRENT)
    assert text.splitlines()[0] == "# agent-process:managed"
    assert "${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}" in text
    workflow = yaml.safe_load(text)
    assert workflow.get("on", workflow.get(True)) == {
        "pull_request": {"types": ["opened", "synchronize"]}
    }
    assert list(workflow["jobs"]) == ["agent-review"]
    job = workflow["jobs"]["agent-review"]
    assert job["uses"] == (
        f"ekolvah/agent-process-distribution/.github/workflows/reusable-agent-review.yml@v{CURRENT}"
    )
    assert "with" not in job
    callee = yaml.safe_load(
        (ROOT / ".github" / "workflows" / "reusable-agent-review.yml").read_text(encoding="utf-8")
    )
    schema = callee.get("on", callee.get(True))["workflow_call"]
    assert not any(spec.get("required") for spec in (schema.get("inputs") or {}).values())
    assert set(job["secrets"]) == set(schema["secrets"])
    assert job["secrets"] == {"claude_code_oauth_token": "${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}"}
    granted = workflow["permissions"]
    for scope, level in callee["permissions"].items():
        assert _LEVELS[granted.get(scope, "none")] >= _LEVELS[level], scope


def test_task_readings_caller_render() -> None:
    """Scenario: Task-readings caller render — the release tag's callee on a merged PR and a
    dispatch; this repository's caller is the same at `@main`."""
    init = load_init()
    text = init._template("task-readings.yml", version=CURRENT)
    assert text.splitlines()[0] == "# agent-process:managed"
    workflow = yaml.safe_load(text)
    assert workflow.get("on", workflow.get(True)) == {
        "pull_request": {"types": ["closed"]},
        "workflow_dispatch": {
            "inputs": {
                "pr": {
                    "description": "Merged PR number to record",
                    "required": True,
                    "type": "number",
                }
            }
        },
    }
    assert list(workflow["jobs"]) == ["task-readings"]
    job = workflow["jobs"]["task-readings"]
    assert job["if"] == (
        "github.event_name == 'workflow_dispatch' || github.event.pull_request.merged"
    )
    callee = "ekolvah/agent-process-distribution/.github/workflows/reusable-task-readings.yml"
    assert job["uses"] == f"{callee}@v{CURRENT}"
    assert job["with"] == {
        "pr": (
            "${{ fromJSON(format('{0}', github.event.pull_request.number || inputs.pr)) }}"
        ),
        "grafana_url": "${{ vars.GRAFANA_URL }}",
    }
    assert job["secrets"] == {
        "grafana_service_account_token": "${{ secrets.GRAFANA_SERVICE_ACCOUNT_TOKEN }}"
    }
    own = yaml.safe_load(
        (ROOT / ".github" / "workflows" / "task-readings.yml").read_text(encoding="utf-8")
    )
    job["uses"] = f"{callee}@main"
    assert {key: own[key] for key in workflow if key != "name"} == {
        key: value for key, value in workflow.items() if key != "name"
    }


def test_init_takes_no_quality_command(sandbox: Sandbox, capfd: pytest.CaptureFixture[str]) -> None:
    """Install asks for no quality command: it seeds one only with a config it creates
    (change ship-quality-toolchain, design D4)."""
    init = load_init()
    runner = Runner(init, HOST, sandbox.github)
    for flag in ["--test", "--setup"]:
        assert install(init, sandbox, "--confirm", flag, "x", runner=runner) == 2, flag
    assert runner.log == []
    assert snapshot(sandbox.root, sandbox.home) == _home(sandbox)


QUALITY = ".github/agent-process-quality.json"
# A config holding only the agent-process block of the current release.
BLOCK_ONLY = (
    "default_install_hook_types: [pre-push]\nrepos:\n  # agent-process:begin\n"
    "  - repo: https://github.com/ekolvah/agent-process-distribution\n"
    f"    rev: v{CURRENT}\n    hooks:\n      - id: quality\n  # agent-process:end\n"
)


def _seeded() -> dict[str, str]:
    return {
        "setup": (
            "set --; for f in requirements.txt requirements-dev.txt;"
            ' do if [ -f "$f" ]; then set -- "$@" -r "$f"; fi; done;'
            ' python -m pip install pre-commit pytest "$@"'
        ),
        "test": "pre-commit run --hook-stage manual --all-files --show-diff-on-failure",
    }


@pytest.mark.parametrize("case", ["fresh", "existing-config", "malformed", "declared"])
def test_quality_command_marker(
    sandbox: Sandbox, capfd: pytest.CaptureFixture[str], case: str
) -> None:
    """Scenarios: Fresh install seeds the declaration, Install without tests, Declared quality
    command — a run that creates the config seeds the declaration; while the repository
    declares no `test` and none is seeded, every run prints one `quality:` status line before
    the `manual` rows and no `manual quality-command` row."""
    init = load_init()
    declaration = sandbox.root / QUALITY
    text = {"malformed": '{"test": ""}', "declared": '{"test": "pytest -q"}'}.get(case)
    if case != "fresh":
        (sandbox.root / ".pre-commit-config.yaml").write_text(BLOCK_ONLY, encoding="utf-8")
        if text is not None:
            declaration.parent.mkdir(parents=True, exist_ok=True)
            declaration.write_text(text, encoding="utf-8")
        commit_seed(sandbox)
    for mode in ["--dry-run", "--confirm"]:
        capfd.readouterr()
        assert install(init, sandbox, mode) == 0
        out = capfd.readouterr().out
        lines = out.splitlines()
        status = [i for i, ln in enumerate(lines) if ln.startswith("quality: ")]
        manual = [i for i, ln in enumerate(lines) if ln.startswith("manual ")]
        assert not any(ln.startswith("manual quality-command") for ln in lines), lines
        if case == "fresh":
            heads = [ln.split(":", 1)[0] for ln in lines]
            assert "planned quality" in heads, lines
            assert heads.index("planned quality") < heads.index("planned pre-commit"), lines
            assert status == [], lines
            if mode == "--dry-run":
                assert not declaration.exists()
            else:
                assert json.loads(declaration.read_text(encoding="utf-8")) == _seeded()
            continue
        if case == "existing-config":
            assert "quality" not in transitions(out), lines
            assert not declaration.exists()
        else:
            assert transitions(out)["quality"] == "unchanged", lines
            assert declaration.read_text(encoding="utf-8") == text
        if case == "declared":
            assert status == [], lines
        else:
            assert len(status) == 1, lines
            assert QUALITY in lines[status[0]] and "CI runs no tests" in lines[status[0]]
            assert all(i > status[0] for i in manual), lines


def test_version_matches_plugin() -> None:
    init = load_init()
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert init.VERSION == plugin["version"]


def test_capture_contract() -> None:
    init = load_init()
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    code = "import sys; sys.stdout.buffer.write('é✓'.encode('utf-8'))"
    captured = init.run([sys.executable, "-c", code], env=env)
    assert captured.stdout == "é✓"
    inherited = init.run([sys.executable, "-c", "pass"], capture=False)
    assert inherited.stdout is None and inherited.stderr is None


@pytest.mark.parametrize(
    ("stdout", "stderr", "present", "absent"),
    [
        (None, None, "output not captured", None),
        (None, "boom", "boom", "not captured"),
        ("out", None, "out", "not captured"),
        ("", "", "exited 1", "not captured"),
    ],
)
def test_failure_keeps_absent_streams_visible(
    tmp_path: Path, stdout: str | None, stderr: str | None, present: str, absent: str | None
) -> None:
    """An uncaptured stream is not captured empty output: the diagnostic says which it was."""
    message = _failure(tmp_path, stdout, stderr)
    assert present in message
    if absent:
        assert absent not in message


def test_failure_names_both_streams(tmp_path: Path) -> None:
    """A cause on stdout survives a non-empty stderr, which comes first."""
    message = _failure(tmp_path, "cause", "failed to push")
    assert "exited 1" in message
    assert "failed to push" in message
    assert "cause" in message
    assert message.index("failed to push") < message.index("cause")


def _failure(tmp_path: Path, stdout: str | None, stderr: str | None) -> str:
    """The `InstallError` message of a command that exits 1 with these streams."""
    init = load_init()
    ctx = init.Context(
        root=tmp_path,
        home=tmp_path,
        platform=HOST,
        runner=lambda cmd, **_: subprocess.CompletedProcess(cmd, 1, stdout, stderr),
        which=lambda name: name,
        repository="",
        version="",
    )
    with pytest.raises(init.InstallError) as raised:
        ctx.call("tool", "arg")
    return str(raised.value)


@pytest.mark.parametrize(("stdout", "present"), [(None, "not captured"), ("", "no JSON")])
def test_gh_read_keeps_absent_stdout_visible(
    tmp_path: Path, stdout: str | None, present: str
) -> None:
    """A read whose stdout was not captured says so, not that `gh` printed nothing."""
    init = load_init()
    ctx = init.Context(
        root=tmp_path,
        home=tmp_path,
        platform=HOST,
        runner=lambda cmd, **_: subprocess.CompletedProcess(cmd, 0, stdout, None),
        which=lambda name: name,
        repository="",
        version="",
    )
    with pytest.raises(init.InstallError) as raised:
        init._gh_json(ctx, "repo", "view", "--json", "owner,name,projectsV2")
    assert present in str(raised.value)
