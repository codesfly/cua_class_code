"""W7 · 看自己露了多少馅 —— 用普通 Playwright 跑一遍指纹检测站。

建立「原来这么多地方露馅」的体感：普通自动化浏览器在检测站上会标红一堆项
（webdriver 标志、指纹不一致……）。再换 Camoufox（w7_camoufox_browser.py）跑一遍对比。

跑前：pip install playwright && playwright install firefox
⚠️ 合规：只是看自己的浏览器特征，不碰任何目标站的数据。
"""
from __future__ import annotations

from playwright.sync_api import sync_playwright

# 公开的指纹/机器人检测演示站（可换）；只读结果，不做任何越界操作
CHECK_URLS = [
    "https://bot.sannysoft.com/",        # 经典 webdriver / 指纹自检页
    "https://browserleaks.com/canvas",   # Canvas 指纹
]


def main() -> int:
    try:
        with sync_playwright() as p:
            browser = p.firefox.launch(headless=False)   # 有头，亲眼看标红项
            try:
                page = browser.new_page()
                for url in CHECK_URLS:
                    try:
                        page.goto(url, timeout=20000, wait_until="domcontentloaded")
                    except Exception as exc:
                        print(f"[warn] 打开 {url} 失败或超时（网络受限时可换检测页）：{exc}")
                        continue
                    print(f"打开 {url} —— 看页面上被标红 / 判为机器人的项")
                    try:
                        input("看完按回车继续…")
                    except EOFError:
                        break
            finally:
                browser.close()
    except Exception as exc:
        print(f"[停] 启动 Firefox 浏览器失败（请确认已执行 playwright install firefox 且存在图形桌面）：{exc}")
        return 1
    print("对照：再用 Camoufox 跑一遍，比较露馅项是否变少。记住——没有一招通杀。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
