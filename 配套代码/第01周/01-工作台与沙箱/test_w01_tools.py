"""W01 离线单元测试：init_project.py、check_env.py 与 Compose 本地绑定检查。"""
from __future__ import annotations

import importlib.util
from pathlib import Path
import subprocess
import sys

import pytest

W01_DIR = Path(__file__).resolve().parent


def _load_module(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, W01_DIR / filename)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_init_project_creates_expected_tree_and_refuses_overwrite(tmp_path: Path) -> None:
    target = tmp_path / "student-repo"
    script = W01_DIR / "init_project.py"

    first = subprocess.run(
        [sys.executable, str(script), str(target)],
        capture_output=True,
        text=True,
    )
    assert first.returncode == 0, first.stderr
    assert (target / ".gitignore").is_file()
    assert (target / "task.md").is_file()
    assert (target / "sandbox" / "docker-compose.yml").is_file()
    assert (target / "lessons" / "W01" / "check_env.py").is_file()
    assert (target / "lessons" / "W01" / "show_cursor.py").is_file()
    assert (target / "lessons" / "W01" / "python_basics.py").is_file()
    assert (target / "lessons" / "W01" / "w1_cheatsheet.md").is_file()
    assert (target / "lessons" / "W02" / "works.py").is_file()
    assert (target / "lessons" / "W03" / "topics.py").is_file()
    assert (target / "lessons" / "W03" / "inbox.conflict.csv").is_file()
    assert (target / "lessons" / "W03" / "requirements.txt").is_file()
    assert (target / "outputs").is_dir()
    assert (target / "evidence").is_dir()
    assert (target / "private" / "lab").is_dir()

    second = subprocess.run(
        [sys.executable, str(script), str(target)],
        capture_output=True,
        text=True,
    )
    assert second.returncode == 1
    assert "目标路径已存在" in second.stderr


def test_init_project_defaults_to_home_cua_camp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mod = _load_module("w01_init_project_default_test", "init_project.py")
    monkeypatch.setattr(mod.Path, "home", classmethod(lambda cls: tmp_path))
    assert mod.main([]) == 0
    expected = tmp_path / "cua-camp"
    assert (expected / "task.md").is_file()
    assert (expected / ".gitignore").is_file()
    with pytest.raises(SystemExit) as exc:
        mod.main([])
    assert exc.value.code == 1


def test_init_project_cleans_partial_dir_on_copy_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mod = _load_module("w01_init_project_test", "init_project.py")
    target = tmp_path / "partial-repo"
    calls = {"count": 0}
    real_copyfile = mod.shutil.copyfile

    def flaky_copy(src, dst, *args, **kwargs):
        calls["count"] += 1
        if calls["count"] == 2:
            raise OSError("simulated disk error")
        return real_copyfile(src, dst, *args, **kwargs)

    monkeypatch.setattr(mod.shutil, "copyfile", flaky_copy)
    with pytest.raises(SystemExit) as exc:
        mod.main([str(target)])
    assert exc.value.code == 1
    assert not target.exists()


def test_check_env_runs_and_handles_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    mod = _load_module("w01_check_env_test", "check_env.py")
    assert mod.main([]) == 0

    def fake_which(cmd: str) -> str | None:
        return f"/usr/bin/{cmd}"

    def fake_run(*args, **kwargs):
        assert kwargs.get("timeout") == mod.COMMAND_TIMEOUT_SECONDS
        raise subprocess.TimeoutExpired(cmd=args[0], timeout=mod.COMMAND_TIMEOUT_SECONDS)

    monkeypatch.setattr(mod.shutil, "which", fake_which)
    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    assert mod.main(["--require-docker"]) == 1


def test_compose_files_bind_loopback_only() -> None:
    sandbox_yml = (W01_DIR / "sandbox" / "docker-compose.yml").read_text(encoding="utf-8")
    ssh_yml = (W01_DIR / "ssh-lab" / "docker-compose.yml").read_text(encoding="utf-8")
    assert "127.0.0.1:${CUA_LAB_PORT:-3001}:3001" in sandbox_yml
    assert '"127.0.0.1:2222:2222"' in ssh_yml
    assert '\n      - "2222:2222"' not in ssh_yml
