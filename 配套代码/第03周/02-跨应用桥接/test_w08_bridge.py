"""第 3 周 02 离线单元测试：w8_hybrid_desktop_to_web.py 路径穿越封堵、损坏 JSON 保护与隔离续跑。"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import types

import pytest

W08_DIR = Path(__file__).resolve().parent
SCRIPT = W08_DIR / "w8_hybrid_desktop_to_web.py"


def _load_w08():
    spec = importlib.util.spec_from_file_location("w08_hybrid_test", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_validate_order_and_resolve_archive_shot_block_traversal(tmp_path: Path) -> None:
    mod = _load_w08()
    archive = tmp_path / "archive"
    archive.mkdir()

    ok = mod.validate_order({"order_id": "A2026-0788", "amount": "328.00"})
    assert ok == {"order_id": "A2026-0788", "amount": "328.00"}
    shot = mod.resolve_archive_shot(archive, ok["order_id"])
    assert shot.is_relative_to(archive.resolve())

    for bad_id in ("../escaped", "/etc/passwd", "a/b", "..", "", "bad id"):
        with pytest.raises(ValueError):
            mod.validate_order({"order_id": bad_id, "amount": "1"})
        with pytest.raises(ValueError):
            mod.resolve_archive_shot(archive, bad_id)


def test_resume_rejects_missing_corrupt_and_traversal_bridge(tmp_path: Path) -> None:
    workdir = tmp_path / "run"
    bridge = workdir / "w8_bridge.json"

    r_missing = subprocess.run(
        [sys.executable, str(SCRIPT), "--resume", "--workdir", str(workdir)],
        capture_output=True,
        text=True,
    )
    assert r_missing.returncode == 1
    assert "[停]" in r_missing.stdout

    workdir.mkdir(parents=True)
    bridge.write_text("{not valid json", encoding="utf-8")
    r_corrupt = subprocess.run(
        [sys.executable, str(SCRIPT), "--resume", "--workdir", str(workdir)],
        capture_output=True,
        text=True,
    )
    assert r_corrupt.returncode == 1
    assert "[停]" in r_corrupt.stdout
    assert "Traceback" not in r_corrupt.stderr

    bridge.write_text(json.dumps({"order_id": "../escaped", "amount": "99"}), encoding="utf-8")
    r_trav = subprocess.run(
        [sys.executable, str(SCRIPT), "--resume", "--workdir", str(workdir)],
        capture_output=True,
        text=True,
    )
    assert r_trav.returncode == 1
    assert "[停]" in r_trav.stdout
    assert not (tmp_path / "escaped.png").exists()
    assert not (workdir / "escaped.png").exists()


def test_break_web_isolates_bridge_inside_workdir_and_mock_resume_succeeds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mod = _load_w08()
    workdir = tmp_path / "w8-work"
    archive = workdir / "archive"
    bridge = workdir / "w8_bridge.json"

    class FakeLocator:
        def fill(self, value: str) -> None:
            pass

        def click(self) -> None:
            pass

        def wait_for(self) -> None:
            pass

    class FakePage:
        def goto(self, url: str) -> None:
            if "nonexistent" in url:
                raise RuntimeError("ERR_FILE_NOT_FOUND")

        def get_by_label(self, label: str) -> FakeLocator:
            return FakeLocator()

        def get_by_role(self, role: str, name: str = "") -> FakeLocator:
            return FakeLocator()

        def get_by_text(self, text: str) -> FakeLocator:
            return FakeLocator()

        def screenshot(self, path: str) -> None:
            Path(path).write_bytes(b"PNG-MOCK")

    class FakeBrowser:
        def new_page(self) -> FakePage:
            return FakePage()

        def close(self) -> None:
            pass

    class FakeChromium:
        def launch(self, headless: bool = True) -> FakeBrowser:
            return FakeBrowser()

    class FakeContext:
        def __enter__(self):
            return types.SimpleNamespace(chromium=FakeChromium())

        def __exit__(self, *args):
            return False

    fake_sync_api = types.ModuleType("playwright.sync_api")
    fake_sync_api.sync_playwright = lambda: FakeContext()  # type: ignore[attr-defined]
    fake_pw = types.ModuleType("playwright")
    fake_pw.sync_api = fake_sync_api  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "playwright", fake_pw)
    monkeypatch.setitem(sys.modules, "playwright.sync_api", fake_sync_api)

    rc_break = mod.main(["--demo", "--break-web", "--workdir", str(workdir)])
    assert rc_break == 2
    assert bridge.is_file()
    assert json.loads(bridge.read_text(encoding="utf-8"))["order_id"] == "A2026-0788"

    rc_resume = mod.main(["--resume", "--workdir", str(workdir)])
    assert rc_resume == 0
    assert (archive / "A2026-0788.png").is_file()
    assert not bridge.exists()
