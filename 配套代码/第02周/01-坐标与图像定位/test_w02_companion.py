"""第 02 周配套代码离线单元测试：autogui_kit 缩放/急停保护、平台守卫与文档规范检查。"""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import types

import pytest

MOD01_DIR = Path(__file__).resolve().parent
WEEK02_DIR = MOD01_DIR.parent


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _install_fake_pyautogui(monkeypatch: pytest.MonkeyPatch) -> types.ModuleType:
    fake = types.ModuleType("pyautogui")

    class FakeFailSafeException(Exception):
        pass

    class _Dim:
        def __init__(self, width: int, height: int) -> None:
            self.width = width
            self.height = height

    fake.FailSafeException = FakeFailSafeException
    fake.FAILSAFE = False
    fake.PAUSE = 0.0
    fake.screenshot = lambda: _Dim(1800, 1200)
    fake.size = lambda: _Dim(900, 600)
    fake.center = lambda box: (box[0] + box[2] // 2, box[1] + box[3] // 2)
    fake.locateOnScreen = lambda *args, **kwargs: None
    fake.click = lambda *args, **kwargs: None
    fake.hotkey = lambda *args, **kwargs: None
    monkeypatch.setitem(sys.modules, "pyautogui", fake)
    return fake


def test_autogui_kit_missing_template_and_retina_scale(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = _install_fake_pyautogui(monkeypatch)
    kit = _load_module("w02_autogui_kit_test", MOD01_DIR / "autogui_kit.py")

    kit.init(failsafe=True, pause=0.1)
    assert fake.FAILSAFE is True
    assert fake.PAUSE == 0.1

    missing = tmp_path / "missing.png"
    assert kit.wait_for(str(missing), timeout=0.1) is None
    assert kit.click_image(str(missing), timeout=0.1, retries=1) is False

    tpl = tmp_path / "btn.png"
    tpl.write_bytes(b"\x89PNG\r\n\x1a\n")
    monkeypatch.setattr(kit, "IS_MAC", True)
    kit._retina_scale_cache = None
    fake.locateOnScreen = lambda *args, **kwargs: (500, 300, 200, 200)
    clicked: list[tuple[float, float]] = []
    fake.click = lambda pos: clicked.append(pos)

    assert kit.click_image(str(tpl), timeout=0.5, retries=0) is True
    assert clicked == [(300.0, 200.0)]


def test_autogui_kit_propagates_failsafe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = _install_fake_pyautogui(monkeypatch)
    kit = _load_module("w02_autogui_kit_failsafe", MOD01_DIR / "autogui_kit.py")
    tpl = tmp_path / "btn.png"
    tpl.write_bytes(b"\x89PNG\r\n\x1a\n")

    def _raise_failsafe(*args, **kwargs):
        raise fake.FailSafeException("corner stop")

    fake.locateOnScreen = _raise_failsafe
    with pytest.raises(fake.FailSafeException):
        kit.wait_for(str(tpl), timeout=0.5)


def test_platform_and_env_guards_exit_cleanly(monkeypatch: pytest.MonkeyPatch) -> None:
    atspi_mod = _load_module(
        "w02_linux_atspi_test", WEEK02_DIR / "02-桌面无障碍树" / "w5_linux_atspi.py"
    )
    monkeypatch.setattr(atspi_mod.sys, "platform", "darwin")
    assert atspi_mod.main() == 1

    win_mod = _load_module(
        "w02_win_uia_test", WEEK02_DIR / "02-桌面无障碍树" / "w5_win_uia.py"
    )
    monkeypatch.setattr(win_mod.sys, "platform", "linux")
    assert win_mod.main() == 1

    mac_mod = _load_module(
        "w02_mac_ax_test", WEEK02_DIR / "02-桌面无障碍树" / "w5_mac_ax.py"
    )
    monkeypatch.setattr(mac_mod.sys, "platform", "linux")
    assert mac_mod.main() == 1

    ai_mod = _load_module(
        "w02_browseruse_test", WEEK02_DIR / "03-浏览器回读" / "w6_browseruse_ai.py"
    )
    monkeypatch.setattr(ai_mod, "load_dotenv", lambda: False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    assert ai_mod.main() == 1


def test_week02_companion_docs_have_no_legacy_or_broken_refs() -> None:
    forbidden_snippets = (
        "1" + "6 周",
        "1" + "6周",
        "审批 hash 从本次 waiting 输出取得",
        "docs/历史资料/",
        "作业题库/",
        "zixungou教程/",
        "/lessons/W05/requirements.txt",
    )
    for path in sorted(WEEK02_DIR.rglob("*")):
        if not path.is_file() or path.name == Path(__file__).name:
            continue
        if path.suffix.lower() not in {".md", ".py", ".txt"}:
            continue
        text = path.read_text(encoding="utf-8")
        for bad in forbidden_snippets:
            assert bad not in text, f"{path.relative_to(WEEK02_DIR)} 残留禁用片段: {bad}"
