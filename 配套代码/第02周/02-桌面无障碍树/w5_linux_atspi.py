"""第 02 周扩展对照 · Linux 元素级 UI 自动化示例（dogtail / AT-SPI），读取 xpad 便签。

这是无障碍树读取的独立扩展示例（主线任务请对照贯穿项目 `desktop_probe.py`）：
按 roleName 识别控件并直接读取 `.text`，不截图、不做 OCR、不算像素坐标。

在课程隔离桌面容器内运行前准备：
  sudo apt-get update
  sudo apt-get install -y xpad at-spi2-core accerciser python3-gi python3-pyatspi gir1.2-gtk-3.0
  export NO_AT_BRIDGE=0
  export GTK_MODULES=gail:atk-bridge
  xpad &                                       # 启动 xpad，贴一两张便签

  # 方式 A（推荐）：安装系统包并用系统解释器运行
  sudo apt-get install -y python3-dogtail
  /usr/bin/python3 w5_linux_atspi.py

  # 方式 B：若在虚拟环境中安装 dogtail，建环境时必须加 --system-site-packages 以继承系统 gi / pyatspi 包
  python3 -m venv --system-site-packages /config/atspi-venv
  /config/atspi-venv/bin/python -m pip install dogtail
  /config/atspi-venv/bin/python w5_linux_atspi.py

对照工具：accerciser（图形化遍历无障碍树）或 dogtail 自带的 sniff。
说明：本脚本依赖 Linux + AT-SPI 会话总线，非 Linux 宿主环境无法直接运行。
"""
from __future__ import annotations

import sys


def collect_xpad_notes(app_name: str = "xpad") -> list[str]:
    if sys.platform != "linux":
        raise RuntimeError("本脚本仅支持 Linux + AT-SPI 环境（请在课程隔离桌面容器内运行）")
    # 惰性 import：没装 dogtail / 不在容器时，只有真正调用才报错
    from dogtail.tree import SearchError, root

    try:
        app = root.application(app_name)
    except SearchError:
        return []
    # xpad 每张便签是一个 role=text 的控件
    nodes = app.findChildren(lambda n: n.roleName == "text")
    return [n.text.strip() for n in nodes if n.text and n.text.strip()]


def main() -> int:
    try:
        notes = collect_xpad_notes()
    except (ImportError, RuntimeError) as error:
        print(f"[停] {error}")
        return 1
    if not notes:
        print("没读到便签：请确认 xpad 正在运行、已贴便签，且 AT-SPI 总线已开启（见文件头说明）。")
        return 0
    print(f"读到 {len(notes)} 张便签：")
    for i, text in enumerate(notes, 1):
        print(f"  [{i}] {text}")
    # 对比演示：拖动 xpad 窗口位置或调整分辨率后再跑，按控件读取的结果保持不变。
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
