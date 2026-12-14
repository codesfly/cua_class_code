"""第 4 周扩展 · 最小 Agent 的 LangGraph 状态图版：暂停恢复、SQLite 检查点、分级审批与幂等收据。

手写 while 循环常见的四类短板，在状态图里逐一补上对应保护机制：
  ① 不能暂停      → interrupt()：跑到高危动作（含高危 UI 点击/输入/热键）停下等人，答复后从断点继续
  ② 崩了从头来    → checkpointer：安装 langgraph-checkpoint-sqlite 时默认落 SQLite，同 thread_id 跨进程恢复
  ③ 危险没人拦    → 分级审批：高风险字段标记 / 高危动作名 / UI 原子动作语义审查（needs_approval）
  ④ 重放怕重做    → 动作摘要幂等收据表（IdempotencyLedger）：执行后写库前中断也不二次执行

图结构（定位与规划部件装进节点，scale/dpr 全部存入 AgentState，不靠闭包存状态）：
    START → think ──(有动作且未达上限)──→ execute → think …
                └──(无动作 / 达到 max_steps)──→ END

跑法：
  python w11_agent_graph.py --demo                       # 本地零 API：脚本化「模型」，含一次删除审批
  printf "y\\n" | python w11_agent_graph.py --demo       # 非交互演示（自动批准）
  python w11_agent_graph.py --demo --in-memory           # 显式使用内存检查点
  python w11_agent_graph.py --demo --db /tmp/w11.sqlite --thread-id run-01
  python w11_agent_graph.py "整理下载目录"               # DeepSeek（deepseek-flash）+ grounding

依赖见同目录 requirements.txt（建议在 .venv 中安装）；LangGraph 1.x（StateGraph / interrupt / Command）。
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import inspect
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


DEFAULT_PLANNER_MODEL = os.environ.get("CUA_PLANNER_MODEL", "deepseek-flash")
API_TIMEOUT_SECONDS = 30.0

# ── 分级审批：高风险字段标记 / 高危动作 / UI 原子动作高危语义 ──────────────

ALWAYS = {"delete", "pay", "send", "submit_credential", "publish"}
NEVER = {"screenshot", "mouse_move", "scroll", "read", "wait"}
UI_ATOMIC_ACTIONS = {"click", "left_click", "double_click", "right_click", "type_text", "type", "press_key"}

HIGH_RISK_KEYWORDS = (
    "删除", "清空", "销毁", "移除", "注销",
    "支付", "付款", "转账", "打款", "结算",
    "发布", "群发", "发送", "提交", "凭证", "授权",
    "delete", "remove", "destroy", "drop",
    "pay", "payment", "transfer", "checkout",
    "publish", "post", "send", "submit", "credential",
)

HIGH_RISK_HOTKEYS = frozenset({
    frozenset({"alt", "f4"}),
    frozenset({"ctrl", "alt", "del"}),
    frozenset({"ctrl", "alt", "delete"}),
    frozenset({"command", "q"}),
    frozenset({"cmd", "q"}),
    frozenset({"shift", "delete"}),
    frozenset({"shift", "del"}),
    frozenset({"delete"}),
})


def _matches_high_risk_text(value: object) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    lowered = value.strip().lower()
    return any(keyword in lowered for keyword in HIGH_RISK_KEYWORDS)


def _is_high_risk_hotkey(combo: object) -> bool:
    if not isinstance(combo, str) or not combo.strip():
        return False
    keys = frozenset(part.strip().lower() for part in combo.split("+") if part.strip())
    return keys in HIGH_RISK_HOTKEYS


def needs_approval(action: dict) -> bool:
    """判断动作是否必须触发人工审批（兼容直接动作名与桌面 UI 原子动作语义）。"""
    if not isinstance(action, dict):
        return True
    if action.get("requires_approval") is True or str(action.get("risk", "")).lower() == "high":
        return True
    action_type = str(action.get("type") or action.get("action") or "").strip().lower()
    if action_type in ALWAYS:
        return True
    if action_type == "transfer":
        amount = action.get("amount", 0)
        if not isinstance(amount, bool) and isinstance(amount, (int, float)) and amount > 500:
            return True
    if action_type in UI_ATOMIC_ACTIONS:
        if action_type == "press_key" and _is_high_risk_hotkey(action.get("combo")):
            return True
        for field in ("target", "label", "text", "path", "description", "combo"):
            if _matches_high_risk_text(action.get(field)):
                return True
        return False
    if action_type in NEVER:
        return False
    return False


# ── 动作摘要与幂等收据表（防崩溃重放二次执行）─────────────────────────

def action_digest(thread_id: str, step: int, action: dict) -> str:
    """对 (thread_id, step, action) 生成确定性 SHA-256 摘要，作为幂等收据主键。"""
    canonical = json.dumps(
        {"thread_id": thread_id, "step": step, "action": action},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class IdempotencyLedger:
    """幂等收据台账：有 db_path 时落 SQLite（跨进程有效），否则用内存字典。"""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else None
        self._mem: dict[str, str] = {}
        if self.db_path is not None:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS action_receipts (
                        action_key TEXT PRIMARY KEY,
                        thread_id  TEXT NOT NULL,
                        step       INTEGER NOT NULL,
                        action_json TEXT NOT NULL,
                        result     TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    )
                    """
                )
                conn.commit()

    def get(self, action_key: str) -> str | None:
        if self.db_path is None:
            return self._mem.get(action_key)
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT result FROM action_receipts WHERE action_key = ?",
                (action_key,),
            ).fetchone()
            return row[0] if row else None

    def record(self, action_key: str, thread_id: str, step: int, action: dict, result: str) -> None:
        if self.db_path is None:
            self._mem.setdefault(action_key, result)
            return
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO action_receipts
                    (action_key, thread_id, step, action_json, result, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    action_key,
                    thread_id,
                    step,
                    json.dumps(action, ensure_ascii=False, sort_keys=True),
                    result,
                    datetime.now(timezone.utc).isoformat(timespec="seconds"),
                ),
            )
            conn.commit()


def compute_recursion_limit(max_steps: int) -> int:
    """每轮至少经历 think + execute 两个节点，动态计算 LangGraph recursion_limit。"""
    return max(64, max(0, int(max_steps)) * 4 + 10)


@contextmanager
def open_checkpointer(db_path: Path | None, *, in_memory: bool = False):
    """优先启用 SqliteSaver；未安装 langgraph-checkpoint-sqlite 或指定 --in-memory 时平滑回退。"""
    if in_memory or db_path is None:
        if in_memory:
            print("[info] 已指定 --in-memory，使用 InMemorySaver（仅单进程有效）。")
        yield InMemorySaver(), "memory"
        return
    try:
        from langgraph.checkpoint.sqlite import SqliteSaver
    except ImportError:
        print(
            "[hint] 未安装 langgraph-checkpoint-sqlite，本次平滑回退为 InMemorySaver"
            "（不可跨进程恢复；安装命令：.venv/bin/python -m pip install langgraph-checkpoint-sqlite）。"
        )
        yield InMemorySaver(), "memory"
        return
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with SqliteSaver.from_conn_string(str(db_path)) as saver:
        yield saver, "sqlite"


# ── 状态与节点 ─────────────────────────────────────────────────────────

class AgentState(TypedDict, total=False):
    goal: str
    thread_id: str
    steps: int
    max_steps: int
    scale: float           # 截图缩放比持久化进状态（跨进程恢复不丢失）
    dpr: float             # 显示器 DPR 持久化进状态
    next_action: dict      # think 产出、execute 消费
    log: list[str]         # 执行记录（审批拒绝也写入，避免模型重复请求同一高危动作）
    done: bool


def _call_executor(executor_fn, act: dict, state: AgentState) -> str:
    params = inspect.signature(executor_fn).parameters
    positional = [
        p for p in params.values()
        if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    has_varargs = any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in params.values())
    if has_varargs or len(positional) >= 2:
        return executor_fn(act, state)
    return executor_fn(act)


def build_graph(model_fn, executor_fn, checkpointer=None, ledger: IdempotencyLedger | None = None):
    """model_fn(state)->dict|None 出下一步动作；executor_fn(act[, state])->str 真执行。
    模型和执行器关在闭包里，所有运行态数据（含 scale/dpr）全部放入 AgentState。"""
    receipt_store = ledger if ledger is not None else IdempotencyLedger()

    def think(state: AgentState) -> dict:
        if state.get("steps", 0) >= state.get("max_steps", 0):
            return {"next_action": {}, "done": True}
        act = model_fn(state)
        if not act:
            return {"next_action": {}, "done": True}
        clean_act = dict(act)
        update: dict = {"done": False}
        if "_scale" in clean_act:
            update["scale"] = float(clean_act.pop("_scale"))
        if "_dpr" in clean_act:
            update["dpr"] = float(clean_act.pop("_dpr"))
        update["next_action"] = clean_act
        return update

    def execute(state: AgentState) -> dict:
        act = state["next_action"]
        current_step = state.get("steps", 0)
        next_step = current_step + 1
        thread_id = str(state.get("thread_id") or "default")
        digest = action_digest(thread_id, next_step, act)

        if needs_approval(act):
            ok = interrupt({
                "action": act,
                "action_hash": digest,
                "step": next_step,
                "ask": "高危动作，确认执行？",
            })
            if not ok:
                # 拒绝记录写回历史，让模型知晓该操作已被否决，避免重复提交同一请求
                return {
                    "log": state.get("log", []) + [f"人工拒绝：{act}"],
                    "steps": next_step,
                    "done": next_step >= state["max_steps"],
                }

        existing = receipt_store.get(digest)
        if existing is not None:
            return {
                "log": state.get("log", []) + [f"幂等重放跳过（已有收据）：{existing}"],
                "steps": next_step,
                "done": next_step >= state["max_steps"],
            }

        outcome = _call_executor(executor_fn, act, state)
        receipt_store.record(digest, thread_id, next_step, act, outcome)
        return {
            "log": state.get("log", []) + [f"已执行：{outcome}"],
            "steps": next_step,
            "done": next_step >= state["max_steps"],
        }

    def route(state: AgentState) -> str:
        return END if state.get("done") else "execute"

    def route_after_execute(state: AgentState) -> str:
        return END if state.get("done") else "think"

    g = StateGraph(AgentState)
    g.add_node("think", think)
    g.add_node("execute", execute)
    g.add_edge(START, "think")
    g.add_conditional_edges("think", route)
    g.add_conditional_edges("execute", route_after_execute)
    return g.compile(checkpointer=checkpointer)


# ── demo 路：脚本化「模型」+ 打印执行器（本地零 API 可跑）────────────────

DEMO_SCRIPT = [
    {"type": "screenshot"},
    {"type": "left_click", "coordinate": [400, 300]},
    {"type": "delete", "path": "report.xlsx"},        # ← 会触发「总是审批」
    {"type": "type", "text": "收尾备注"},
]


def demo_model(state: AgentState) -> dict | None:
    """按脚本出动作，出完返回 None（=完成）。真模型见 build_real_components。"""
    i = state.get("steps", 0)
    return DEMO_SCRIPT[i] if i < len(DEMO_SCRIPT) else None


def demo_executor(act: dict) -> str:
    return f"(demo){act}"


# ── 真模型路：复用最小 Agent 双模型部件（scale/dpr 全入状态，无闭包状态）──────

def build_real_components(planner_model: str, grounding_model: str):
    """返回 LangGraph 节点使用的 model/executor。

    截图进入 grounding；DeepSeek Planner 只看结构化观察。执行器由宿主掌握，
    并将每轮 scale 与 dpr 写入 AgentState，确保跨进程恢复后坐标换算一致。
    """
    from openai import OpenAI

    w10_dir = Path(__file__).resolve().parents[1] / "01-最小Agent循环"
    if str(w10_dir) not in sys.path:
        sys.path.insert(0, str(w10_dir))
    from w10_mini_agent import (  # noqa: PLC0415
        ask_planner,
        detect_dpr,
        do_action,
        observe_screen,
        take_screenshot,
    )

    planner = OpenAI(
        api_key=os.environ["DEEPSEEK_API_KEY"],
        base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        timeout=API_TIMEOUT_SECONDS,
    )
    grounder = OpenAI(
        api_key=os.environ["GROUNDING_API_KEY"],
        base_url=os.environ["GROUNDING_BASE_URL"],
        timeout=API_TIMEOUT_SECONDS,
    )

    def model_fn(state: AgentState) -> dict | None:
        png, scale, _ = take_screenshot()
        dpr = float(state.get("dpr") or detect_dpr())
        observation = observe_screen(grounder, png, grounding_model)
        recent = state.get("log", [])[-5:]
        history = [
            {
                "role": "user",
                "content": f"可信用户目标：{state['goal']}\n最近本地执行日志：{recent}",
            },
        ]
        action = ask_planner(planner, history, observation, planner_model)
        if action.get("action") == "finish":
            return None
        kind = str(action.pop("action"))
        public = {k: v for k, v in action.items() if not k.startswith("_")}
        return {"type": kind, **public, "_scale": scale, "_dpr": dpr}

    def executor_fn(action: dict, state: AgentState) -> str:
        payload = {
            "action": action.get("type", ""),
            **{key: value for key, value in action.items() if key != "type"},
        }
        scale = float(state.get("scale", 1.0))
        dpr = float(state.get("dpr", 1.0))
        return do_action(payload, scale, dpr)

    return model_fn, executor_fn


# ── 主入口：跑图 + interrupt 应答循环 ───────────────────────────────────

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="第 4 周 LangGraph 版 Agent（暂停/恢复/分级审批/幂等收据）")
    parser.add_argument("goal", nargs="?", default="演示一轮")
    parser.add_argument("--demo", action="store_true", help="脚本化模型，本地零 API 可跑")
    parser.add_argument("--max-steps", type=int, default=10)
    parser.add_argument("--planner-model", default=DEFAULT_PLANNER_MODEL)
    parser.add_argument("--grounding-model", default=os.environ.get("GROUNDING_MODEL", ""))
    parser.add_argument(
        "--db",
        type=Path,
        default=Path(tempfile.gettempdir()) / "cua_w11_agent.sqlite",
        help="SQLite 检查点与幂等收据数据库路径（未装 langgraph-checkpoint-sqlite 时自动回退内存）",
    )
    parser.add_argument("--in-memory", action="store_true", help="使用内存检查点（不写入磁盘）")
    parser.add_argument("--thread-id", default="w11-run", help="运行会话 thread_id（同 ID 可续跑）")
    args = parser.parse_args(argv)

    required = ["DEEPSEEK_API_KEY", "GROUNDING_API_KEY", "GROUNDING_BASE_URL"]
    missing = [] if args.demo else [name for name in required if not os.environ.get(name)]
    if not args.demo and not args.grounding_model:
        missing.append("GROUNDING_MODEL")
    if missing:
        print("[skip] 真模型路缺少环境变量：" + ", ".join(missing))
        print("       先跑 --demo 看暂停、审批与恢复机制。")
        return 0

    model_fn, executor_fn = (
        (demo_model, demo_executor)
        if args.demo
        else build_real_components(args.planner_model, args.grounding_model)
    )
    ledger_db = None if args.in_memory else args.db
    ledger = IdempotencyLedger(ledger_db)

    with open_checkpointer(args.db, in_memory=args.in_memory) as (saver, backend):
        app = build_graph(model_fn, executor_fn, checkpointer=saver, ledger=ledger)
        cfg = {
            "configurable": {"thread_id": args.thread_id},
            "recursion_limit": compute_recursion_limit(args.max_steps),
        }
        initial_state: AgentState = {
            "goal": args.goal,
            "thread_id": args.thread_id,
            "steps": 0,
            "max_steps": args.max_steps,
            "scale": 1.0,
            "dpr": 1.0,
            "log": [],
            "done": False,
        }
        result = app.invoke(initial_state, cfg)
        while "__interrupt__" in result:
            payload = result["__interrupt__"][0].value
            try:
                ans = input(f"[审批] {payload['action']} {payload['ask']} [y/N] ").strip().lower() == "y"
            except EOFError:
                print("\n[hold] 无人值守（EOF）→ fail-closed：拒绝高危动作并安全停止")
                app.invoke(Command(resume=False), cfg)
                return 1
            result = app.invoke(Command(resume=ans), cfg)
        print(f"=== 运行日志（checkpointer={backend}, thread_id={args.thread_id}）===")
        for line in result.get("log", []):
            print(" ", line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
