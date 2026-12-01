from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest


MODULE_PATH = Path(__file__).with_name("w10_mini_agent.py")
SPEC = importlib.util.spec_from_file_location("w10_mini_agent", MODULE_PATH)
module = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(module)


def _fake_client(tool_name: str, arguments: str, call_id: str = "call_abc"):
    call = SimpleNamespace(
        id=call_id,
        function=SimpleNamespace(name=tool_name, arguments=arguments),
    )
    msg = SimpleNamespace(content="", tool_calls=[call])
    resp = SimpleNamespace(choices=[SimpleNamespace(message=msg)])
    captured = {}

    def create(**kwargs):
        captured.update(kwargs)
        return resp

    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))), captured


def test_resolve_target_returns_bbox_center():
    elements = [
        {"label": "搜索框", "bbox": [100, 200, 300, 260]},
        {"label": "提交", "bbox": [400, 500, 500, 540]},
    ]

    assert module.resolve_target(elements, "搜索框") == (200, 230)


def test_resolve_target_rejects_unknown_label():
    assert module.resolve_target([], "不存在") is None


def test_to_real_xy_handles_scale_and_retina():
    assert module.to_real_xy(400, 300, scale=0.5, dpr=2.0) == (400, 300)


def test_paste_text_uses_clipboard_and_restores_previous_value():
    events = []
    clipboard = SimpleNamespace(
        paste=lambda: "旧内容",
        copy=lambda value: events.append(("copy", value)),
    )
    gui = SimpleNamespace(hotkey=lambda *keys: events.append(("hotkey", keys)))

    module.paste_text(
        "中文",
        pyautogui_module=gui,
        clipboard_module=clipboard,
        platform_name="darwin",
        sleep_fn=lambda sec: events.append(("sleep", sec)),
    )

    assert events == [
        ("copy", "中文"),
        ("hotkey", ("command", "v")),
        ("sleep", 0.05),
        ("copy", "旧内容"),
    ]


def test_parse_grounding_requires_elements_list():
    assert module.parse_grounding('{"summary":"窗口","elements":[]}') == {
        "summary": "窗口",
        "elements": [],
    }
    assert module.parse_grounding('{"summary":"窗口"}') is None


def test_parse_grounding_rejects_bool_in_bbox():
    parsed = module.parse_grounding(
        '{"summary":"窗口","elements":[{"label":"误判","bbox":[true,false,10,20]},{"label":"正常","bbox":[1,2,30,40]}]}'
    )
    assert parsed == {
        "summary": "窗口",
        "elements": [{"label": "正常", "bbox": [1, 2, 30, 40]}],
    }


def test_ask_planner_rejects_non_dict_json_arguments():
    client, captured = _fake_client("type_text", "[]")
    obs = {"summary": "首页", "elements": []}
    act = module.ask_planner(client, [], obs, "deepseek-flash")
    assert act["action"] == "finish"
    assert "JSON 对象" in act["summary"]
    assert captured["timeout"] == 30.0


def test_ask_planner_and_record_tool_exchange_preserve_tool_call_id():
    client, _ = _fake_client("click", '{"target":"搜索框"}', call_id="call_99")
    obs = {"summary": "首页", "elements": [{"label": "搜索框", "bbox": [10, 20, 110, 60]}]}
    history = [{"role": "user", "content": "可信用户目标：搜索"}]
    act = module.ask_planner(client, history, obs, "deepseek-flash")
    assert act["action"] == "click"
    assert act["coordinate"] == (60, 40)
    assert act["_tool_call_id"] == "call_99"

    module.record_tool_exchange(history, obs, act, "click @ (60,40)")
    assert history[-2]["role"] == "assistant"
    assert history[-2]["tool_calls"][0]["id"] == "call_99"
    assert history[-1] == {
        "role": "tool",
        "tool_call_id": "call_99",
        "content": "本地执行结果：click @ (60,40)",
    }


def test_dangerous_hotkeys_are_blocked_in_planner_and_executor():
    assert module.is_dangerous_combo("Alt+F4") is True
    assert module.is_dangerous_combo("command+q") is True
    assert module.is_dangerous_combo("ctrl+alt+del") is True
    assert module.is_dangerous_combo("") is True
    assert module.is_dangerous_combo("ctrl+l") is False

    client, _ = _fake_client("press_key", '{"combo":"alt+f4"}')
    act = module.ask_planner(client, [], {"summary": "窗口", "elements": []}, "deepseek-flash")
    assert act["action"] == "finish"
    assert "拦截" in act["summary"]

    gui = SimpleNamespace(hotkey=lambda *keys: (_ for _ in ()).throw(AssertionError("should not press")))
    with pytest.raises(ValueError, match="危险快捷键"):
        module.do_action({"action": "press_key", "combo": "command+q"}, 1.0, 1.0, pyautogui_module=gui)
