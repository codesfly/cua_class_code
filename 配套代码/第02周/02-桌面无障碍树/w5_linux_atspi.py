"""W5 · Linux 元素级 UI 自动化 demo（dogtail / AT-SPI），读 xpad 便签。

这是无障碍树读取的独立教学版（主线对照贯穿项目 `desktop_probe.py`）——
按 roleName 认控件，直接读 .text——不截图、不 OCR、不算坐标。

跑前（在 W1 沙箱里）：
  sudo apt install -y xpad at-spi2-core accerciser
  export GTK_MODULES=gail:atk-bridge          # 让应用把无障碍信息暴露出来
  # 有 gsettings 时再开一下总开关：
  # gsettings set org.gnome.desktop.interface toolkit-accessibility true
  xpad &                                       # 起 xpad，贴一两张便签
  /config/cua-venv/bin/python -m pip install -r /lessons/W05/requirements.txt
  /config/cua-venv/bin/python w5_linux_atspi.py

对照工具：accerciser（图形化遍历无障碍树）或 dogtail 自带的 sniff。
说明：本脚本依赖沙箱 + AT-SPI 总线，非 Linux 宿主环境跑不了。
"""
from __future__ import annotations

import sys


def collect_xpad_notes(app_name: str = "xpad") -> list[str]:
    if sys.platform != "linux":
        raise RuntimeError("本脚本仅支持 Linux + AT-SPI 环境（请在课程沙箱容器内运行）")
    # 惰性 import：没装 dogtail / 不在沙箱时，只有真正调用才报错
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
        print("没读到便签——确认 xpad 在跑、贴了便签，且 AT-SPI 总线已开（见文件头）。")
        return 0
    print(f"读到 {len(notes)} 张便签：")
    for i, text in enumerate(notes, 1):
        print(f"  [{i}] {text}")
    # 对比演示：把沙箱分辨率 / xpad 窗口位置改一改再跑——元素版结果不变，
    # 因为它认的是控件不是像素（W4 的截图坐标版这时会读偏 / 读空）。
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
