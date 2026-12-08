"""Tests for `.agent-process/scripts/ci_check.py` — the pre-commit gate runner.

Covers `CHECKS` step parity, module-discovery exclusions, runner exit
codes, and the capture-failure path that must name its real cause.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from scripts import ci_check
from scripts.ci_check import _find_modules, _has_product_scope, _run, _tracked_files, run_selected

_ROOT = Path(__file__).resolve().parent.parent.parent
_PROCESS_PYPROJECT = _ROOT / ".agent-process" / "pyproject.toml"
_PRE_COMMIT_CONFIG = _ROOT / ".pre-commit-config.yaml"


def _init_repo(tmp_path: Path) -> None:
    """A committed, clean repo — enough for `git rev-parse HEAD` and a stable status."""
    subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp_path, check=True)
    (tmp_path / "tracked.py").write_text("tracked = True\n", encoding="utf-8")
    subprocess.run(["git", "add", "tracked.py"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "--quiet", "-m", "init"], cwd=tmp_path, check=True)


def _head(tmp_path: Path) -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout.strip()


class TestStepParity:
    """The core defect: ci.yml duplicated the check list by hand and drifted —
    some registry checks were silently missing in CI. The caller passes check names
    to the callee, so parity remains enforceable without copying workflow steps."""

    def test_full_runner_visits_every_registered_check(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # A temporary repo, not the real one: `run_selected()` now consults
        # `.ci_check_stamp` at cwd, and this test must not read or write the
        # maintainer's own stamp file.
        _init_repo(tmp_path)
        monkeypatch.chdir(tmp_path)
        called: list[str] = []
        monkeypatch.setattr(
            ci_check,
            "CHECKS",
            {"first": lambda: called.append("first"), "second": lambda: called.append("second")},
        )

        run_selected()

        assert called == ["first", "second"]


class TestHasProductScope:
    """`_has_product_scope()` decides whether the bare product pytest/size pass
    runs at all. A bare consumer render (nothing but the rendered process
    payload) must read as no scope; anything with product configuration or
    product source outside `_PROCESS_PATHS` must read as having scope — even
    when the consumer uses a config filename other than `pyproject.toml`
    (`pytest.ini`, `setup.cfg`, `tox.ini`).
    """

    @staticmethod
    def _bare_process_render(tmp_path: Path) -> None:
        subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, check=True)
        process = tmp_path / ".agent-process" / "scripts"
        process.mkdir(parents=True)
        (process / "ci_check.py").write_text("process = True\n", encoding="utf-8")
        owned_test = tmp_path / "tests" / "agent_process"
        owned_test.mkdir(parents=True)
        (owned_test / "test_ci_check.py").write_text("owned = True\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)

    def test_false_for_a_bare_render_with_only_reserved_process_paths(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self._bare_process_render(tmp_path)
        monkeypatch.chdir(tmp_path)

        assert _has_product_scope() is False

    def test_true_when_root_pyproject_toml_exists(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self._bare_process_render(tmp_path)
        (tmp_path / "pyproject.toml").write_text("[project]\nname = 'p'\n", encoding="utf-8")
        monkeypatch.chdir(tmp_path)

        assert _has_product_scope() is True

    @pytest.mark.parametrize("config_name", ["pytest.ini", "setup.cfg", "tox.ini"])
    def test_true_for_a_non_pyproject_product_config_file(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, config_name: str
    ) -> None:
        self._bare_process_render(tmp_path)
        (tmp_path / config_name).write_text("[pytest]\n", encoding="utf-8")
        monkeypatch.chdir(tmp_path)

        assert _has_product_scope() is True

    def test_true_when_a_product_python_file_exists_without_any_config_file(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self._bare_process_render(tmp_path)
        (tmp_path / "product.py").write_text("product = True\n", encoding="utf-8")
        subprocess.run(["git", "add", "product.py"], cwd=tmp_path, check=True)
        monkeypatch.chdir(tmp_path)

        assert _has_product_scope() is True


class TestProductScopeExcludesProcessPaths:
    """The bare (unscoped) product-side pass must not re-touch `_PROCESS_PATHS`.

    A consumer with no config of its own re-collects
    `tests/agent_process` and `.agent-process` under its own root config —
    which lacks the process's `pythonpath` —
    producing failures that have nothing to do with product code (the second
    `pytest` pass re-collects the process suite and fails to import `scripts`)."""

    @pytest.fixture(autouse=True)
    def _force_product_scope(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(ci_check, "_has_product_scope", lambda: True)

    @staticmethod
    def _capture(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
        calls: list[list[str]] = []
        monkeypatch.setattr(ci_check, "_run", calls.append)
        return calls

    def test_bare_pytest_pass_ignores_the_process_paths(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls = self._capture(monkeypatch)

        ci_check.check_pytest()

        bare = calls[1]
        assert "--ignore=.agent-process" in bare
        assert "--ignore=tests/agent_process" in bare

    def test_every_pytest_pass_runs_in_parallel(self, monkeypatch: pytest.MonkeyPatch) -> None:
        calls = self._capture(monkeypatch)

        ci_check.check_pytest()

        assert len(calls) == 2
        for command in calls:
            index = command.index("-n")
            assert command[index + 1] == "auto"


class TestFindModules:
    @staticmethod
    def _repository_with_mypy_candidates(tmp_path: Path) -> None:
        subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, check=True)
        (tmp_path / ".gitignore").write_text("evidence/\n", encoding="utf-8")
        (tmp_path / "tracked.py").write_text("tracked = True\n", encoding="utf-8")
        (tmp_path / "new_module.py").write_text("new = True\n", encoding="utf-8")
        evidence = tmp_path / "evidence"
        evidence.mkdir()
        (evidence / "planning_probe.py").write_text("probe = True\n", encoding="utf-8")
        subprocess.run(["git", "add", ".gitignore", "tracked.py"], cwd=tmp_path, check=True)

    def test_excludes_audit_tmp_and_pytest_cache(self) -> None:
        modules = set(_find_modules())
        assert (
            ".agent-process/scripts/ci_check.py".replace("/", "\\") in modules
            or ".agent-process/scripts/ci_check.py" in modules
        )
        assert not any(".audit-tmp" in m for m in modules)
        assert not any("pytest-cache-files-" in m for m in modules)

    def test_untracked_unignored_python_file_is_in_scope_before_git_add(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self._repository_with_mypy_candidates(tmp_path)
        monkeypatch.chdir(tmp_path)

        assert "new_module.py" in _find_modules()

    def test_ignored_python_probe_is_out_of_scope(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self._repository_with_mypy_candidates(tmp_path)
        monkeypatch.chdir(tmp_path)

        modules = {name.replace("\\", "/") for name in _find_modules()}
        assert "evidence/planning_probe.py" not in modules

    def test_tracked_python_files_remain_in_scope(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self._repository_with_mypy_candidates(tmp_path)
        monkeypatch.chdir(tmp_path)

        assert "tracked.py" in _find_modules()

    def test_tracked_python_file_deleted_before_staging_is_out_of_scope(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self._repository_with_mypy_candidates(tmp_path)
        (tmp_path / "tracked.py").unlink()
        monkeypatch.chdir(tmp_path)

        assert "tracked.py" not in _find_modules()


class TestStamp:
    """`.ci_check_stamp` lets a full run skip checks already verified for this
    exact, clean tree. Every test runs in a temporary repo
    (never the real one) since `run_selected()` now touches a stamp file at
    cwd.

    Not every case here is provable RED against unmodified `ci_check.py`:
    a "must not record" assertion is trivially true before the recording
    mechanism exists at all. Only the three positive-behavior tests
    (skip-when-verified, record-when-none, record-updates-on-mismatch) are
    run through `check_red.py`; the rest are regression guards for the
    control-flow guards added alongside the base mechanism, confirmed by a
    normal green run after implementation.
    """

    @pytest.fixture(autouse=True)
    def _no_ci_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        # GitHub Actions sets `CI=true` for every job step, including this test
        # run itself — without clearing it, "not in CI" tests would silently pick
        # up the real CI branch and never observe the stamp read/write they check.
        monkeypatch.delenv("CI", raising=False)

    @staticmethod
    def _stamp(tmp_path: Path) -> Path:
        return tmp_path / ".ci_check_stamp"

    @staticmethod
    def _spy_checks() -> tuple[dict[str, Any], list[str]]:
        called: list[str] = []
        checks = {
            "first": lambda: called.append("first"),
            "second": lambda: called.append("second"),
        }
        return checks, called

    def test_full_run_skips_registered_checks_when_stamp_matches_clean_head(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _init_repo(tmp_path)
        monkeypatch.chdir(tmp_path)
        self._stamp(tmp_path).write_text(_head(tmp_path), encoding="utf-8")
        checks, called = self._spy_checks()
        monkeypatch.setattr(ci_check, "CHECKS", checks)

        run_selected()

        assert called == []

    def test_full_run_executes_and_records_stamp_when_none_exists(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _init_repo(tmp_path)
        monkeypatch.chdir(tmp_path)
        checks, called = self._spy_checks()
        monkeypatch.setattr(ci_check, "CHECKS", checks)

        run_selected()

        assert called == ["first", "second"]
        assert self._stamp(tmp_path).read_text(encoding="utf-8").strip() == _head(tmp_path)

    def test_full_run_executes_when_stamp_head_does_not_match(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _init_repo(tmp_path)
        monkeypatch.chdir(tmp_path)
        self._stamp(tmp_path).write_text("0" * 40, encoding="utf-8")
        checks, called = self._spy_checks()
        monkeypatch.setattr(ci_check, "CHECKS", checks)

        run_selected()

        assert called == ["first", "second"]
        assert self._stamp(tmp_path).read_text(encoding="utf-8").strip() == _head(tmp_path)

    def test_full_run_executes_when_working_tree_is_dirty_and_records_nothing(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _init_repo(tmp_path)
        monkeypatch.chdir(tmp_path)
        (tmp_path / "tracked.py").write_text("tracked = False\n", encoding="utf-8")
        checks, called = self._spy_checks()
        monkeypatch.setattr(ci_check, "CHECKS", checks)

        run_selected()

        assert called == ["first", "second"]
        assert not self._stamp(tmp_path).exists()

    def test_full_run_does_not_record_stamp_when_a_check_fails(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _init_repo(tmp_path)
        monkeypatch.chdir(tmp_path)

        def failing() -> None:
            raise SystemExit(1)

        monkeypatch.setattr(ci_check, "CHECKS", {"first": failing})

        with pytest.raises(SystemExit):
            run_selected()

        assert not self._stamp(tmp_path).exists()

    def test_full_run_does_not_record_stamp_when_head_moves_during_run(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _init_repo(tmp_path)
        monkeypatch.chdir(tmp_path)
        original_head = _head(tmp_path)

        def moves_head() -> None:
            subprocess.run(
                ["git", "commit", "--quiet", "--allow-empty", "-m", "concurrent"],
                cwd=tmp_path,
                check=True,
            )

        monkeypatch.setattr(ci_check, "CHECKS", {"first": moves_head})

        run_selected()

        assert not self._stamp(tmp_path).exists()
        assert _head(tmp_path) != original_head

    def test_full_run_ignores_an_existing_stamp_under_ci_environment(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _init_repo(tmp_path)
        monkeypatch.chdir(tmp_path)
        self._stamp(tmp_path).write_text(_head(tmp_path), encoding="utf-8")
        monkeypatch.setenv("CI", "true")
        checks, called = self._spy_checks()
        monkeypatch.setattr(ci_check, "CHECKS", checks)

        run_selected()

        assert called == ["first", "second"]

    def test_full_run_does_not_record_a_stamp_under_ci_environment(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _init_repo(tmp_path)
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv("CI", "true")
        checks, called = self._spy_checks()
        monkeypatch.setattr(ci_check, "CHECKS", checks)

        run_selected()

        assert called == ["first", "second"]
        # A fresh stamp appearing here would prove the record path ran despite
        # the CI guard — no stamp existed beforehand.
        assert not self._stamp(tmp_path).exists()

    def test_only_mode_neither_reads_nor_writes_the_stamp(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _init_repo(tmp_path)
        monkeypatch.chdir(tmp_path)
        self._stamp(tmp_path).write_text("0" * 40, encoding="utf-8")
        checks, called = self._spy_checks()
        monkeypatch.setattr(ci_check, "CHECKS", checks)

        run_selected(only="first")

        assert called == ["first"]
        assert self._stamp(tmp_path).read_text(encoding="utf-8").strip() == "0" * 40


def test_list_prints_the_registry(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    called: list[str] = []
    checks = {
        "first": lambda: called.append("first"),
        "second": lambda: called.append("second"),
    }
    monkeypatch.setattr(ci_check, "CHECKS", checks)
    monkeypatch.setattr(sys, "argv", ["ci_check.py", "--list"])

    ci_check.main()

    assert json.loads(capsys.readouterr().out) == ["first", "second"]
    assert called == []


def test_targets_beyond_one_command_line(monkeypatch: pytest.MonkeyPatch) -> None:
    paths = [f"src/{i:04d}/" + "x" * 71 for i in range(600)]
    assert all(len(path) == 80 for path in paths)
    prefix = ci_check._secrets_cmd([])
    commands: list[list[str]] = []

    def run(cmd: list[str]) -> None:
        commands.append(cmd)
        if paths[-1] in cmd:
            sys.exit(1)

    monkeypatch.setattr(ci_check, "_tracked_files", lambda: paths)
    monkeypatch.setattr(ci_check, "_run", run)

    with pytest.raises(SystemExit) as exit_info:
        ci_check.check_secrets()

    assert exit_info.value.code == 1
    assert len(commands) > 1
    assert all(len(subprocess.list2cmdline(cmd)) <= 32767 for cmd in commands)
    assert all(cmd[: len(prefix)] == prefix for cmd in commands)
    assert [path for cmd in commands for path in cmd[len(prefix) :]] == paths


class TestMypyManifest:
    def test_requests_cached_and_untracked_excluding_standard_ignores(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls: list[list[str]] = []
        (tmp_path / "tracked.py").write_text("tracked = True\n", encoding="utf-8")
        (tmp_path / "new_module.py").write_text("new = True\n", encoding="utf-8")
        monkeypatch.chdir(tmp_path)

        def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
            calls.append(cmd)
            return subprocess.CompletedProcess(
                args=cmd,
                returncode=0,
                stdout=b"tracked.py\0new_module.py\0",
                stderr=b"",
            )

        monkeypatch.setattr(subprocess, "run", fake_run)

        assert _find_modules() == ["tracked.py", "new_module.py"]
        assert calls == [["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]]


class TestRunner:
    def test_unknown_check_name_exits_nonzero(self) -> None:
        # Fail-fast on a typo'd --only name (so a bad ci.yml reference is loud, not silent).
        with pytest.raises(SystemExit) as exc:
            run_selected("definitely-not-a-real-check")
        assert exc.value.code != 0

    def test_nonzero_step_exits_nonzero(self, monkeypatch: pytest.MonkeyPatch) -> None:
        # A failing subprocess must propagate as sys.exit(1), not be swallowed.
        def fake_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
            return subprocess.CompletedProcess(args=args, returncode=1, stdout="", stderr="")

        monkeypatch.setattr(subprocess, "run", fake_run)
        with pytest.raises(SystemExit) as exc:
            _run(["any-command"])
        assert exc.value.code != 0


class TestTrackedFilesCaptureFailure:
    """Broken `git ls-files` capture means unknown scope, not an empty list.

    This pins the **distinguishing** decision rather than mere validation: an
    empty list quietly reaches the secret gate, which prints "no files to scan —
    refusing to report a vacuous pass." The message has the right form but the
    **wrong cause**, sending the operator to investigate an empty repository
    instead of fixing capture.
    """

    def test_none_stdout_exits_two(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
            return subprocess.CompletedProcess(args=cmd, returncode=0, stdout=None, stderr=None)

        monkeypatch.setattr(subprocess, "run", fake_run)
        with pytest.raises(SystemExit) as exc:
            _tracked_files()
        assert exc.value.code == 2
        out = capsys.readouterr().out
        assert "file set is unknown" in out
        assert "no files to scan" not in out, "must not read as an empty repository"

    def test_git_failure_exits_two(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
            return subprocess.CompletedProcess(args=cmd, returncode=128, stdout=b"", stderr=b"")

        monkeypatch.setattr(subprocess, "run", fake_run)
        with pytest.raises(SystemExit) as exc:
            _tracked_files()

        assert exc.value.code == 2
        assert "git ls-files failed" in capsys.readouterr().out

    def test_mypy_manifest_none_stdout_exits_two(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
            return subprocess.CompletedProcess(args=cmd, returncode=0, stdout=None, stderr=None)

        monkeypatch.setattr(subprocess, "run", fake_run)
        with pytest.raises(SystemExit) as exc:
            _find_modules()

        assert exc.value.code == 2
        assert "file set is unknown" in capsys.readouterr().out

    def test_mypy_manifest_git_failure_exits_two(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
            return subprocess.CompletedProcess(args=cmd, returncode=128, stdout=b"", stderr=b"")

        monkeypatch.setattr(subprocess, "run", fake_run)
        with pytest.raises(SystemExit) as exc:
            _find_modules()

        assert exc.value.code == 2
        assert "git ls-files failed" in capsys.readouterr().out


class TestComplexityLimits:
    """Function complexity and module size are limited by standard linters; a
    complexity suppression that no longer suppresses anything fails too."""

    @staticmethod
    def _process_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, module: str) -> None:
        subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, check=True)
        scripts = tmp_path / ".agent-process" / "scripts"
        scripts.mkdir(parents=True)
        (tmp_path / ".agent-process" / "pyproject.toml").write_text(
            _PROCESS_PYPROJECT.read_text(encoding="utf-8"), encoding="utf-8"
        )
        (tmp_path / ".pre-commit-config.yaml").write_text(
            _PRE_COMMIT_CONFIG.read_text(encoding="utf-8"), encoding="utf-8"
        )
        (scripts / "subject.py").write_text(module, encoding="utf-8")
        (tmp_path / "tests" / "agent_process").mkdir(parents=True)
        subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
        monkeypatch.chdir(tmp_path)

    def test_function_over_complexity_limit_fails_lint(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capfd: pytest.CaptureFixture[str],
    ) -> None:
        branches = "".join(f"    if x == {i}:\n        y += {i}\n" for i in range(11))
        module = f"def tangled(x: int) -> int:\n    y = 0\n{branches}    return y\n"
        self._process_repo(tmp_path, monkeypatch, module)

        with pytest.raises(SystemExit):
            ci_check.check_lint()

        out = capfd.readouterr().out
        assert "C901" in out
        assert "tangled" in out

    def test_module_over_size_limit_fails_module_size(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capfd: pytest.CaptureFixture[str],
    ) -> None:
        self._process_repo(tmp_path, monkeypatch, "x = 1\n" * 1000)
        ci_check.check_module_size()

        (tmp_path / ".agent-process" / "scripts" / "subject.py").write_text(
            "x = 1\n" * 1001, encoding="utf-8"
        )
        with pytest.raises(SystemExit):
            ci_check.check_module_size()

        assert "subject.py" in capfd.readouterr().out

    @pytest.mark.parametrize(
        ("config_name", "config"),
        [
            ("pytest.ini", "[pytest]\n"),
            ("pyproject.toml", "[project]\nname = 'p'\n"),
            ("pyproject.toml", "[tool.pylint.main]\njobs = 1\n"),
        ],
    )
    def test_product_scope_without_pylint_config_is_not_size_checked(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capfd: pytest.CaptureFixture[str],
        config_name: str,
        config: str,
    ) -> None:
        """A consumer's product code gets no limit it did not configure."""
        self._process_repo(tmp_path, monkeypatch, "x = 1\n")
        (tmp_path / config_name).write_text(config, encoding="utf-8")
        (tmp_path / "product.py").write_text("x = 1\n" * 1001, encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)

        ci_check.check_module_size()

        assert "product scope: no [tool.pylint]" in capfd.readouterr().out

    def test_stale_baseline_fails_lint(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capfd: pytest.CaptureFixture[str],
    ) -> None:
        module = "def simple() -> int:  # noqa: C901 -- baseline: x\n    return 1\n"
        self._process_repo(tmp_path, monkeypatch, module)

        with pytest.raises(SystemExit):
            ci_check.check_lint()

        assert "RUF100" in capfd.readouterr().out


def test_lint_runs_the_commit_stage_hooks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    """Scenario: Edit-time check in the gate — `lint` runs the config's `pre-commit`-stage
    hooks over all files, and no `pre-push`-stage hook."""
    python = Path(sys.executable).as_posix()

    def hook(hook_id: str, code: str, stage: str) -> dict[str, object]:
        return {
            "id": hook_id,
            "name": hook_id,
            "entry": f'"{python}" -c "{code}"',
            "language": "unsupported",
            "stages": [stage],
            "always_run": True,
            "pass_filenames": False,
        }

    config = {
        "repos": [
            {
                "repo": "local",
                "hooks": [
                    hook("finding", "print('finding:'); raise SystemExit(1)", "pre-commit"),
                    hook("pushed", "open('ran', 'w').close()", "pre-push"),
                ],
            }
        ]
    }
    _init_repo(tmp_path)
    (tmp_path / ".pre-commit-config.yaml").write_text(json.dumps(config), encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    monkeypatch.chdir(tmp_path)

    with pytest.raises(SystemExit):
        ci_check.check_lint()

    assert "finding:" in capfd.readouterr().out
    assert not (tmp_path / "ran").exists()


class TestTestImports:
    """A test module never imports another test module; helper modules stay importable."""

    def test_test_module_importing_test_module_fails(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capfd: pytest.CaptureFixture[str],
    ) -> None:
        subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, check=True)
        (tmp_path / "pyproject.toml").write_text(
            (_PROCESS_PYPROJECT.parent.parent / "pyproject.toml").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        tests = tmp_path / "tests" / "publisher"
        tests.mkdir(parents=True)
        (tests / "test_a.py").write_text("A = 1\n", encoding="utf-8")
        (tests / "test_b.py").write_text("from tests.publisher.test_a import A\n", encoding="utf-8")
        (tests / "helper.py").write_text("H = 1\n", encoding="utf-8")
        (tests / "test_c.py").write_text("from tests.publisher.helper import H\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
        monkeypatch.chdir(tmp_path)

        with pytest.raises(SystemExit):
            run_selected("test-imports")

        captured = capfd.readouterr()
        out = captured.out + captured.err
        assert "tests.publisher.test_b" in out
        assert "tests.publisher.test_a" in out
        assert "test_c" not in out


class TestMypy:
    """`ci_check` type-checks its modules; a helper imported by package path maps once."""

    def test_type_error_fails_mypy(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capfd: pytest.CaptureFixture[str],
    ) -> None:
        subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, check=True)
        (tmp_path / "pyproject.toml").write_text(
            (_PROCESS_PYPROJECT.parent.parent / "pyproject.toml").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        tests = tmp_path / "tests" / "agent_process"
        tests.mkdir(parents=True)
        (tests / "helper.py").write_text("H = 1\n", encoding="utf-8")
        (tests / "test_x.py").write_text(
            "from tests.agent_process.helper import H\n", encoding="utf-8"
        )
        scripts = tmp_path / ".agent-process" / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "subject.py").write_text('x: int = "s"\n', encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
        monkeypatch.chdir(tmp_path)

        with pytest.raises(SystemExit):
            run_selected("mypy")

        captured = capfd.readouterr()
        out = captured.out + captured.err
        assert "subject.py" in out
        assert "[assignment]" in out
        assert "found twice" not in out
