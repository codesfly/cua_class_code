"""第 3 周选修 · 浏览器特征自检：用普通 Playwright 访问公开指纹检测页观察常见暴露项。

用于直观观察普通自动化浏览器在公开自检页上会被标出的特征项
（如 webdriver 标志与环境特征差异），可再与 Camoufox（w7_camoufox_browser.py）对比。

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
                    print(f"打开 {url} ：查看页面上被标红或识别为自动化的特征项")
                    try:
                        input("看完按回车继续…")
                    except EOFError:
                        break
            finally:
                browser.close()
    except Exception as exc:
        print(f"[停] 启动 Firefox 浏览器失败（请确认已执行 playwright install firefox 且存在图形桌面）：{exc}")
        return 1
    print("对照：可再用 Camoufox 访问同一自检页观察差异；单一工具只能覆盖部分特征，仍需配合会话隔离与人工核验。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
