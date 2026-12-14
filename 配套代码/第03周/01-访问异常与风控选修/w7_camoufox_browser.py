"""第 3 周选修 · Camoufox 演示：浏览器层内核级特征对照。

要渲染、要交互时还得开浏览器。Playwright Stealth 在 JS 层打补丁、会失效（尤其 Firefox）；
Camoufox 是开源重编译的 Firefox，从 C++ 内核改指纹，包了 Playwright 的 API，用法接近。

⚠️ 2026-07 快照：官方 checkpoint release 是 v150.0.2，但稳定 PyPI wrapper 可能不同步。
   用前同时核 release、pip show camoufox，并在目标架构跑 smoke test；失败就回退普通 Playwright
   或人工流程。arm64 沙箱跑不动就 x86 录屏 / 选做。
⚠️ 合规：只在合法场景用。跑前：pip install camoufox（首次会拉 Firefox 内核）。
"""
from __future__ import annotations

from camoufox.sync_api import Camoufox   # 用 Python 库，旧 launcher 已弃用


def main() -> None:
    # 内核级改指纹的 Firefox；指纹由 BrowserForge 自动生成贴近真实分布
    with Camoufox(headless=True) as browser:
        page = browser.new_page()
        page.goto("https://example.com")
        print("标题：", page.title())
        # 复用会话同理（~ 不会自动展开，需先 os.path.expanduser）：
        # state = os.path.expanduser("~/.cua-sessions/auth_state.json")
        # ctx = browser.new_context(storage_state=state)
        # 对比：先用普通 Playwright 跑指纹检测站、再用 Camoufox 跑，看露馅项变少没


if __name__ == "__main__":
    main()
