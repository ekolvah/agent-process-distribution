"""The managed auto-merge workflow (change auto-merge-every-pr): its render, and its guard run
by bash as the runner runs it, without the App's client id or key."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

import yaml

from tests.agent_process.git_bash import git_bash
from tests.publisher.init_harness import CURRENT, ROOT, load_init

OWN = ROOT / ".github" / "workflows" / "auto-merge.yml"
READY = "steps.app.outputs.ready == 'true'"


def _job(text: str) -> dict[str, Any]:
    workflow = yaml.safe_load(text)
    (name,) = workflow["jobs"]
    assert name == "auto-merge"
    return workflow["jobs"][name]


def test_auto_merge_workflow_render() -> None:
    """Scenario: Auto-merge workflow render."""
    init = load_init()
    text = init._template(Path(init.AUTO_MERGE).name, version=CURRENT)
    assert text.splitlines()[0] == "# agent-process:managed"
    assert text == OWN.read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)
    assert workflow.get("on", workflow.get(True)) == {
        "pull_request_target": {"types": ["opened", "reopened", "ready_for_review"]}
    }
    job = _job(text)
    assert job["if"] == (
        "github.event.pull_request.draft == false"
        " && github.event.pull_request.head.repo.full_name == github.repository"
    )
    assert job["environment"] == "auto-merge"
    steps = job["steps"]
    assert not [step for step in steps if "actions/checkout" in step.get("uses", "")]
    (mint,) = [step for step in steps if step.get("uses", "").startswith("actions/")]
    assert mint["uses"] == "actions/create-github-app-token@v3"
    assert mint["if"] == READY
    assert mint["with"] == {
        "client-id": "${{ vars.AGENT_APP_CLIENT_ID }}",
        "private-key": "${{ secrets.AGENT_APP_KEY }}",
    }
    merge = steps[-1]
    assert merge["if"] == READY
    assert merge["env"]["GH_TOKEN"] == f"${{{{ steps.{mint['id']}.outputs.token }}}}"
    assert merge["env"]["PR"] == "${{ github.event.pull_request.number }}"
    assert merge["run"].split() == ["gh", "pr", "merge", "--auto", "--squash", '"$PR"']


def test_app_key_missing(tmp_path: Path) -> None:
    """Scenario: App key missing — the guard warns naming both, calls no `gh`, succeeds, and
    sets no output the mint and merge steps run on."""
    (guard, *_) = _job(OWN.read_text(encoding="utf-8"))["steps"]
    assert guard["id"] == "app"
    assert set(guard["env"]) == {"AGENT_APP_CLIENT_ID", "AGENT_APP_KEY"}
    bin_dir, called = tmp_path / "bin", tmp_path / "gh-called"
    bin_dir.mkdir()
    (bin_dir / "gh").write_text(f"#!/bin/sh\ntouch '{called.as_posix()}'\nexit 1\n")
    (bin_dir / "gh").chmod(0o755)
    output = tmp_path / "output"

    def guarded(client_id: str, key: str) -> subprocess.CompletedProcess[str]:
        output.write_text("")
        return subprocess.run(
            [git_bash(), "-eo", "pipefail", "-c", guard["run"]],
            env={
                **os.environ,
                "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
                "GITHUB_OUTPUT": str(output),
                "AGENT_APP_CLIENT_ID": client_id,
                "AGENT_APP_KEY": key,
            },
            capture_output=True,
            encoding="utf-8",
            check=False,
        )

    for client_id, key in (("", ""), ("Iv23id", ""), ("", "key")):
        done = guarded(client_id, key)
        assert done.returncode == 0, done
        (warning,) = [ln for ln in done.stdout.splitlines() if ln.startswith("::warning::")]
        assert "AGENT_APP_CLIENT_ID" in warning and "AGENT_APP_KEY" in warning, warning
        assert "ready=true" not in output.read_text(), (client_id, key)
    done = guarded("Iv23id", "key")
    assert done.returncode == 0 and "::warning::" not in done.stdout, done
    assert output.read_text().split() == ["ready=true"]
    assert not called.exists()
