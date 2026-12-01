from __future__ import annotations

import importlib.util
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command


MODULE_PATH = Path(__file__).with_name("w11_agent_graph.py")
SPEC = importlib.util.spec_from_file_location("w11_agent_graph", MODULE_PATH)
module = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(module)


def test_max_steps_one_executes_exactly_one_action():
    executed = []

    def model(state):
        return {"type": "read"}

    def executor(action):
        executed.append(action)
        return "ok"

    app = module.build_graph(model, executor)
    result = app.invoke({
        "goal": "读一次",
        "steps": 0,
        "max_steps": 1,
        "log": [],
        "done": False,
    })

    assert executed == [{"type": "read"}]
    assert result["done"] is True


def test_max_steps_zero_executes_zero_actions():
    executed = []

    def model(state):
        return {"type": "read"}

    def executor(action):
        executed.append(action)
        return "ok"

    app = module.build_graph(model, executor)
    result = app.invoke({
        "goal": "零步限制",
        "steps": 0,
        "max_steps": 0,
        "log": [],
        "done": False,
    })

    assert executed == []
    assert result["steps"] == 0
    assert result["done"] is True


def test_max_steps_35_succeeds_with_dynamic_recursion_limit():
    executed = []

    def model(state):
        return {"type": "read"}

    def executor(action):
        executed.append(action)
        return "ok"

    app = module.build_graph(model, executor, checkpointer=InMemorySaver())
    cfg = {
        "configurable": {"thread_id": "t-35"},
        "recursion_limit": module.compute_recursion_limit(35),
    }
    result = app.invoke({
        "goal": "跑 35 步",
        "thread_id": "t-35",
        "steps": 0,
        "max_steps": 35,
        "log": [],
        "done": False,
    }, cfg)

    assert len(executed) == 35
    assert result["steps"] == 35
    assert result["done"] is True


def test_needs_approval_catches_w10_high_risk_ui_actions():
    # W10 planner_tools 输出的是 click / type_text / press_key 等原子动作
    assert module.needs_approval({"type": "click", "target": "删除按钮"}) is True
    assert module.needs_approval({"type": "click", "target": "立即发布"}) is True
    assert module.needs_approval({"type": "click", "target": "确认支付"}) is True
    assert module.needs_approval({"type": "click", "target": "submit order"}) is True
    assert module.needs_approval({"type": "press_key", "combo": "Alt+F4"}) is True
    assert module.needs_approval({"type": "click", "target": "普通按钮", "risk": "high"}) is True
    assert module.needs_approval({"type": "click", "target": "搜索框"}) is False
    assert module.needs_approval({"type": "read"}) is False


def test_interrupt_approve_and_reject_with_checkpointer():
    # 批准分支
    executed_ok = []
    app_ok = module.build_graph(
        lambda s: {"type": "click", "target": "删除草稿"} if s["steps"] == 0 else None,
        lambda a: (executed_ok.append(a), "deleted")[1],
        checkpointer=InMemorySaver(),
    )
    cfg_ok = {"configurable": {"thread_id": "t-approve"}}
    paused = app_ok.invoke(
        {"goal": "删草稿", "thread_id": "t-approve", "steps": 0, "max_steps": 3, "log": [], "done": False},
        cfg_ok,
    )
    assert "__interrupt__" in paused
    assert executed_ok == []
    resumed_ok = app_ok.invoke(Command(resume=True), cfg_ok)
    assert len(executed_ok) == 1
    assert any("已执行：deleted" in line for line in resumed_ok["log"])

    # 拒绝分支
    executed_no = []
    app_no = module.build_graph(
        lambda s: {"type": "click", "target": "删除草稿"} if s["steps"] == 0 else None,
        lambda a: (executed_no.append(a), "deleted")[1],
        checkpointer=InMemorySaver(),
    )
    cfg_no = {"configurable": {"thread_id": "t-reject"}}
    paused_no = app_no.invoke(
        {"goal": "删草稿", "thread_id": "t-reject", "steps": 0, "max_steps": 3, "log": [], "done": False},
        cfg_no,
    )
    assert "__interrupt__" in paused_no
    resumed_no = app_no.invoke(Command(resume=False), cfg_no)
    assert executed_no == []
    assert any("人工拒绝" in line for line in resumed_no["log"])


def test_idempotent_replay_does_not_execute_twice(tmp_path):
    db_file = tmp_path / "receipts.sqlite"
    ledger = module.IdempotencyLedger(db_file)
    action = {"type": "delete", "path": "report.xlsx"}
    digest = module.action_digest("t-replay", 1, action)
    # 模拟：动作上次已真执行并写入收据，但在 checkpoint 推进前进程崩溃
    ledger.record(digest, "t-replay", 1, action, "already-deleted")

    calls = []
    app = module.build_graph(
        lambda s: action if s["steps"] == 0 else None,
        lambda a: (calls.append(a), "second-delete")[1],
        checkpointer=InMemorySaver(),
        ledger=ledger,
    )
    cfg = {"configurable": {"thread_id": "t-replay"}}
    paused = app.invoke(
        {"goal": "删文件", "thread_id": "t-replay", "steps": 0, "max_steps": 3, "log": [], "done": False},
        cfg,
    )
    assert "__interrupt__" in paused
    done = app.invoke(Command(resume=True), cfg)
    assert calls == []
    assert any("幂等重放跳过" in line for line in done["log"])


def test_eof_fail_closed_exits_nonzero(monkeypatch, tmp_path):
    def raise_eof(_prompt=""):
        raise EOFError("stdin closed")

    monkeypatch.setattr("builtins.input", raise_eof)
    rc = module.main(["--demo", "--in-memory", "--thread-id", "t-eof", "--db", str(tmp_path / "x.sqlite")])
    assert rc == 1


def test_scale_and_dpr_persisted_in_state():
    seen = []

    def model(state):
        if state["steps"] == 0:
            return {"type": "click", "target": "搜索框", "coordinate": [200, 100], "_scale": 0.5, "_dpr": 2.0}
        return None

    def executor(action, state):
        seen.append((state["scale"], state["dpr"]))
        return "clicked"

    app = module.build_graph(model, executor, checkpointer=InMemorySaver())
    cfg = {"configurable": {"thread_id": "t-state"}}
    res = app.invoke(
        {"goal": "点搜索", "thread_id": "t-state", "steps": 0, "max_steps": 3, "scale": 1.0, "dpr": 1.0, "log": [], "done": False},
        cfg,
    )
    assert seen == [(0.5, 2.0)]
    assert res["scale"] == 0.5
    assert res["dpr"] == 2.0
