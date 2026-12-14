"""第 6 周 · 信息澄清示例：待确认清单 + 单轮集中提问。

真实需求经常缺少必要条件，例如「帮我查上周数据做个图」（未指明日期口径、统计指标与图表类型）。
稳妥处理步骤：
  ① 列「待确认清单」：先把所有影响结果的不确定点集中列出来
  ② 走「单轮集中澄清」：**攒齐一次问清**（避免每遇到一个缺口就打断一次）
  ③ 中途补充新信息（渐进）：影响当前任务结果时才再次询问
  ④ 无人值守（EOF）：fail-closed 安全停止并返回非零退出码，不凭猜测继续

跑法（interrupt 版，衔接第 4 周的中断点；依赖见同目录 requirements.txt）：
  printf "1\\n销量\\n柱状\\ny\\n" | python ambiguity.py --demo   # 非交互演示
  python ambiguity.py --demo < /dev/null                        # 无人值守 → fail-closed 退出 1
  python ambiguity.py --demo                                    # 交互：自己答
"""
from __future__ import annotations

import sys
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


class TaskState(TypedDict, total=False):
    task: str
    answers: dict
    new_table: str      # 中途冒出来的新信息（渐进）
    result: str


def detect_unclear_points(task: str) -> list[str]:
    """列不确定点。真实版交给 LLM 判断；样板用规则演示「模糊指令」的形态。"""
    unclear = []
    if "上周" in task:
        unclear.append("「上周」指哪个日期范围？（1=上自然周 2=近7天）")
    if "数据" in task:
        unclear.append("要的「数据」是什么指标？（销量 / 访问量 / …）")
    if "图" in task:
        unclear.append("图要什么形式？（柱状 / 折线）")
    return unclear


def clarify_node(state: TaskState) -> dict:
    """澄清回合：攒齐一次问清，拿到答复再动手，不逐个打断。"""
    unclear = detect_unclear_points(state["task"])
    if not unclear:
        return {"answers": {}}
    answers = interrupt({"待确认": unclear, "ask": "开工前先确认这几点（一次答清）"})
    return {"answers": answers}


def work_node(state: TaskState) -> dict:
    """任务执行到一半，本地出现一张新表（渐进补充信息）：影响任务才再次询问。"""
    if state.get("new_table") and "并入" not in state.get("answers", {}):
        keep = interrupt({"新表": state["new_table"], "ask": "刚出现的新表要并进当前分析吗？"})
        merged = "（含新表）" if keep else "（不含新表）"
        return {"result": f"已按确认项完成：{state['answers']}{merged}"}
    return {"result": f"已按确认项完成：{state['answers']}"}


def build():
    g = StateGraph(TaskState)
    g.add_node("clarify", clarify_node)
    g.add_node("work", work_node)
    g.add_edge(START, "clarify")
    g.add_edge("clarify", "work")
    g.add_edge("work", END)
    return g.compile(checkpointer=InMemorySaver())


def main(argv=None) -> int:
    args_list = sys.argv[1:] if argv is None else list(argv)
    if "--demo" not in args_list:
        print("[skip] 跑 --demo 看「待确认清单 + 一个澄清回合」的完整过程。")
        return 0
    app = build()
    cfg = {"configurable": {"thread_id": "amb-1"}}
    result = app.invoke({"task": "帮我查上周数据做个图", "new_table": "六月补录.xlsx"}, cfg)
    while "__interrupt__" in result:
        payload = result["__interrupt__"][0].value
        try:
            if "待确认" in payload:
                print(f"[agent] {payload['ask']}：")
                answers = {}
                for q in payload["待确认"]:
                    answers[q.split("？")[0]] = input(f"  - {q} ").strip()
                result = app.invoke(Command(resume=answers), cfg)
            else:
                ans = input(f"[agent] {payload['ask']}（{payload.get('新表', '')}）[y/N] ").strip().lower() == "y"
                result = app.invoke(Command(resume=ans), cfg)
        except EOFError:
            print("\n[hold] 无人值守（EOF）→ fail-closed：信息未澄清前安全停止，不盲猜执行。")
            return 1
    print(f"[done] {result['result']}")
    print("要点：先列待确认清单一次问清，不凭猜测硬跑；中途出现新信息且影响任务时才再次确认。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
