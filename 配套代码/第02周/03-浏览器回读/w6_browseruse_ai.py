"""第 02 周扩展对照 · Browser-use 示例：把页面探索交给 AI 模型规划。

灵活、适合未知页面，但耗时更长、按次消耗 token、存在跑偏可能。
与 w6_playwright_manual.py 对应同一类任务，用来对照「确定性脚本 vs AI 规划」。

版本提示：本例按 0.13.4 接口核验。运行前可用
   `.venv/bin/python -m pip show browser-use` 确认版本，并对照官方 Supported Models 文档。
运行前准备：
  .venv/bin/python -m pip install -r requirements.txt
  在项目根目录 .env 写入 DEEPSEEK_API_KEY=sk-...，或在终端 export DEEPSEEK_API_KEY=sk-...
"""
from __future__ import annotations

import asyncio
import os
import sys

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv() -> bool:
        return False


async def run_agent() -> int:
    load_dotenv()
    if not os.environ.get("DEEPSEEK_API_KEY", "").strip():
        print("[停] 缺少环境变量 DEEPSEEK_API_KEY（请先在 .env 中配置或执行 export DEEPSEEK_API_KEY=...）。")
        return 1

    try:
        from browser_use import Agent, ChatDeepSeek
    except ImportError:
        print("[停] 尚未安装 browser-use，请先在虚拟环境执行：.venv/bin/python -m pip install -r requirements.txt")
        return 1

    model_name = os.environ.get("DEEPSEEK_MODEL", "deepseek-flash")
    agent = Agent(
        task="打开 example.com，点进 More information 链接，把跳转后页面的标题读出来",
        llm=ChatDeepSeek(model=model_name),
        use_vision=False,  # 纯文本路线：本例依赖 Browser-use 的 DOM / AX 表示
    )
    # max_steps 一定要给：否则它可能反复试错耗 token
    result = await agent.run(max_steps=15)

    # 运行完把 AI 最终返回的结果打印出来，与手写版的 print(page.title()) 对照。
    # 版本升级后若接口变化，以官方文档为准。
    print("AI 最终结果：", result.final_result())
    return 0


def main() -> int:
    return asyncio.run(run_agent())


if __name__ == "__main__":
    sys.exit(main())
