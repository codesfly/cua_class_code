"""第 02 周扩展对照 · 手写 Playwright 示例：每一步由确定性脚本控制。

精确、可靠、零模型费用：打开页面 → 点击链接 → 读取标题，全程确定性执行。
运行前准备（在宿主机虚拟环境中执行）：
  .venv/bin/python -m pip install playwright
  .venv/bin/python -m playwright install chromium      # 安装浏览器内核（只需一次）
  .venv/bin/python w6_playwright_manual.py

对照同目录 w6_browseruse_ai.py（同一个任务交给 AI 规划），体会两种方式的取舍。
"""
from __future__ import annotations

from playwright.sync_api import sync_playwright


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)   # 有头，先看着它动；稳了再切无头
        page = browser.new_page()
        page.goto("https://example.com")

        # auto-wait：点之前自动等元素出现、可点，不用裸 sleep。
        # get_by_role 就是把桌面无障碍树「按 role + name 找控件」搬到了网页里。
        page.get_by_role("link", name="More information").click()
        print("跳转后标题：", page.title())

        browser.close()


if __name__ == "__main__":
    main()
