"""W9 · DeepSeek Planner + grounding + executor 的离线循环骨架。

本文件故意不连 API：先让学员看懂三个角色和循环出口。W10 再把 Fake 观察、
Fake 规划和打印执行器替换成真实 grounding、DeepSeek（deepseek-flash）Tool Calls 与 pyautogui。
"""
from __future__ import annotations

import sys


def fake_grounding(step: int) -> dict:
    """模拟截图识别结果；界面内容仍按不可信数据处理。"""
    return {
        "trust": "untrusted",
        "summary": "浏览器首页，有一个搜索框",
        "elements": [{"label": "搜索框", "bbox": [100, 100, 500, 160]}],
        "step": step,
    }


def fake_planner(goal: str, observation: dict, step: int) -> dict:
    """模拟 DeepSeek：只根据可信目标和结构化观察选择一个动作。"""
    if step == 1:
        return {"action": "click", "target": "搜索框", "coordinate": [300, 130]}
    if step == 2:
        return {"action": "type_text", "text": "课程"}
    return {"action": "finish", "summary": "离线骨架演示完成"}


def fake_execute(action: dict) -> str:
    """执行器占位采用打印，不触碰真实桌面。"""
    return f"(offline) {action}"


def run_loop(goal: str, max_steps: int = 5) -> list[dict]:
    log: list[dict] = []
    for step in range(1, max_steps + 1):
        observation = fake_grounding(step)
        action = fake_planner(goal, observation, step)
        log.append(action)
        if action["action"] == "finish":
            print(f"[done] {action['summary']}")
            return log
        print(f"[step {step}] {fake_execute(action)}")
    print(f"[stop] 达到步数上限 {max_steps}")
    return log


def main(argv: list[str]) -> int:
    goal = argv[0] if argv else "在搜索框输入课程"
    run_loop(goal)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
