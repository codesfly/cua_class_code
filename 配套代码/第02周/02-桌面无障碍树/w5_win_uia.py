"""W5 · Windows 元素级 UI 自动化 demo（uiautomation）。

按 role/name 认控件，直接读写它的值——不算坐标、不截图。
跑前：在虚拟环境执行 .venv/bin/python -m pip install -r requirements.txt；先打开记事本（Notepad），随便敲一行字。

⚠️ 版本差异：本 demo 针对**经典记事本**（窗口 ClassName=Notepad、内含 EditControl）。
   Windows 11 的**新版记事本**（WinUI 重写）控件树不同——窗口类名与编辑控件都可能变，
   `EditControl()` 未必命中。两条路任选其一：
     1) 设置 → 应用 → 默认应用 里把记事本切回经典版，或装经典 Notepad；
     2) 用 Inspect.exe（切 UI Automation 模式）现场念出新版的 ControlType/ClassName，
        照着把下面的查找条件改掉。
   找不到窗口不会乱点，只会提示——不会误操作，放心试。

对照工具：Inspect.exe（Windows SDK 自带）——切到 UI Automation 模式，
悬停控件看 ControlType / Name / 可用 Pattern，代码里照着写。
"""
from __future__ import annotations

import sys
from typing import Any


def find_notepad(auto: Any) -> Any | None:
    """找记事本主窗口：先按经典 ClassName 找，找不到再按标题兜底（覆盖部分新版）。"""
    # searchDepth=1 只在桌面顶层找，快；ClassName 比标题稳（标题随文件名变）
    win = auto.WindowControl(searchDepth=1, ClassName="Notepad")
    if win.Exists(maxSearchSeconds=2):
        return win
    # 兜底：按标题里带「记事本 / Notepad」找（新版窗口类名变了，但标题还在）
    for sub in ("记事本", "Notepad"):
        win = auto.WindowControl(searchDepth=1, SubName=sub)
        if win.Exists(maxSearchSeconds=1):
            return win
    return None


def main() -> int:
    if sys.platform != "win32":
        print("[停] 本脚本仅支持 Windows（UI Automation）环境。")
        return 1
    try:
        import uiautomation as auto
    except ImportError:
        print("[停] 尚未安装 uiautomation，请先在虚拟环境执行：.venv/bin/python -m pip install -r requirements.txt")
        return 1

    win = find_notepad(auto)
    if win is None:
        print("没找到记事本窗口——先打开记事本再跑。")
        print("若是 Win11 新版记事本仍找不到：切回经典版，或用 Inspect.exe 重新确认控件（见文件头说明）。")
        return 1

    edit = win.EditControl()                       # 窗口里第一个编辑框控件（经典记事本）
    if not edit.Exists(maxSearchSeconds=2):
        print("找到窗口但没认到编辑框——多半是 Win11 新版记事本（控件是 Document/RichEdit）。")
        print("用 Inspect.exe 念出真实 ControlType，把这行 EditControl() 换成对应控件。")
        return 1
    value_pattern = edit.GetValuePattern()
    if value_pattern is None:
        print("[停] 当前编辑控件不支持 ValuePattern（常见于 Win11 新版记事本 Document/RichEdit 控件），请用 Inspect.exe 改用 TextPattern 或切回经典记事本。")
        return 1

    # 读：直接拿控件的值，不 OCR、不截图
    print("当前内容：", repr(value_pattern.Value))

    # 写：直接设值，不模拟逐键、不算坐标
    value_pattern.SetValue("元素级写入：按控件操作，换分辨率也不会偏")
    after_pattern = edit.GetValuePattern()
    print("已写入。再读一次：", repr(after_pattern.Value if after_pattern else None))

    # 判断点：Excel 单元格用 UIA 元素树又慢又脆，那种场景该走 win32com / openpyxl。
    # 元素方案是工具不是信仰——原生文本控件用它，表格数据用 API。
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
