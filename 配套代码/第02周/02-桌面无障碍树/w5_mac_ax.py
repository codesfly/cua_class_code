"""第 02 周扩展对照 · macOS 元素级 UI 自动化示例（atomacos / AXUIElement）。

按 AXRole 认控件，直接读它的 AXValue，不截图、不算坐标。
运行前准备：
  - .venv/bin/python -m pip install -r requirements.txt  # macOS 下会安装 atomacos（不是停更的 Python 2 老库 atomac）
  - 系统设置 → 隐私与安全性 → 辅助功能：把运行脚本的程序（终端 / iTerm / VS Code）勾上
    （与鼠标控制共用同一个开关；未授权会抛 AXErrorAPIDisabled）
  - 先打开「备忘录」，新建一条便签输入几行文字。

对照工具：Accessibility Inspector（Xcode 自带 / Additional Tools for Xcode），
悬停控件查看 AXRole / AXTitle / AXValue，属性名以检查器显示为准。
"""
from __future__ import annotations

import sys


def main() -> int:
    if sys.platform != "darwin":
        print("[停] 本脚本仅支持 macOS（AXUIElement）环境。")
        return 1
    try:
        import atomacos
    except ImportError:
        print("[停] 尚未安装 atomacos，请先在虚拟环境执行：.venv/bin/python -m pip install -r requirements.txt")
        return 1

    # 按 bundle id 拿应用引用（备忘录）；未启动时会抛 ValueError
    try:
        app = atomacos.getAppRefByBundleId("com.apple.Notes")
    except Exception as error:
        print(f"[停] 无法连接「备忘录」（请确认已打开且已授辅助功能权限）：{error}")
        return 1

    windows = app.windows()
    if not windows:
        print("没找到备忘录窗口：请先打开「备忘录」再运行。")
        return 1

    # 递归找所有文本区控件（findAllR = recursive，连子孙一起找）
    text_areas = windows[0].findAllR(AXRole="AXTextArea")
    if not text_areas:
        print("没读到文本控件：请确认便签里有内容，或用 Accessibility Inspector 核对 AXRole。")
        return 1

    # 直接读 AXValue，不截图、不做 OCR
    print("便签内容：", repr(text_areas[0].AXValue))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
