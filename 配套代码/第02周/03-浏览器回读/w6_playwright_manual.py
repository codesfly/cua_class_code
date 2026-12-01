"""W6 · 手写 Playwright demo —— 每一步都自己控制。

精确、可靠、便宜：开页 → 点链接 → 读标题，全程自己写。
跑前：
  pip install playwright
  playwright install chromium      # 装浏览器内核（只需一次）

对照 w6_browseruse_ai.py（同一个任务交给 AI），体会两种活法的取舍。
"""
from __future__ import annotations

from playwright.sync_api import sync_playwright


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)   # 有头，先看着它动；稳了再切无头
        page = browser.new_page()
        page.goto("https://example.com")

        # auto-wait：点之前自动等元素出现、可点，不用裸 sleep。
        # get_by_role 就是 W5「按 role + name 找控件」搬到了网页里。
        page.get_by_role("link", name="More information").click()
        print("跳转后标题：", page.title())

        browser.close()


if __name__ == "__main__":
    main()
