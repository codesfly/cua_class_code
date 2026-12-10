# W5 语法速查 · 元素级 UI 自动化（三平台）

无障碍树三件事在三平台只是换个叫法，先记这张对照表，再看各平台最小定位片段。

## role / name / value 三平台叫法对照

| 概念 | 是什么 | Windows（UIA） | macOS（AX） | Linux（AT-SPI） |
|---|---|---|---|---|
| **role** | 控件类型（按钮 / 文本框 / 列表项） | `ControlType` | `AXRole`（如 `AXTextArea`） | `roleName`（如 `text`） |
| **name** | 可见标签 / 可访问名 | `Name` | `AXTitle` | `name` |
| **value** | 控件里装的内容 | `ValuePattern.Value` | `AXValue` | `text` / `value` |
| Inspector 工具 | 写代码前先用它念控件 | `Inspect.exe`（Win SDK） | Accessibility Inspector（Xcode） | accerciser / dogtail sniff |
| Python 库 | | `uiautomation` / `pywinauto(uia)` | `atomacos`（**不是** `atomac`） | `dogtail`（底层 `pyatspi2`） |

> 定位优先用 **role + 顺序/层级**，`name` 当辅助：`name` 会随系统语言翻译，单靠一个固定字符串容易失效。

## 最小定位片段

```python
# ── Windows：uiautomation ───────────────────────────────
import uiautomation as auto
win = auto.WindowControl(searchDepth=1, ClassName="Notepad")
edit = win.EditControl()                       # 按 role 找编辑框
print(edit.GetValuePattern().Value)            # 读值
edit.GetValuePattern().SetValue("元素级写入")   # 写值

# ── macOS：atomacos（pip install atomacos）──────────────
import atomacos
app = atomacos.getAppRefByBundleId("com.apple.Notes")
ta = app.windows()[0].findAllR(AXRole="AXTextArea")   # 递归找文本区
print(ta[0].AXValue)                                   # 读 AXValue
# 前置：辅助功能里授权运行脚本的程序（和 W4 同一个开关）

# ── Linux：dogtail（沙箱 + AT-SPI 总线）──────────────────
from dogtail.tree import root
app = root.application("xpad")
nodes = app.findChildren(lambda n: n.roleName == "text")
print([n.text for n in nodes])                 # 读便签文字

# ── 元素优先 + 视觉兜底（复用 W4 的 autogui_kit 当 fallback）──
import time
def read_robust(by_element, by_vision, timeout=8):
    end = time.time() + timeout
    while time.time() < end:
        try:
            v = by_element()
            if v:
                return v
        except Exception:
            pass
        time.sleep(0.5)
    return by_vision()                          # 元素拿不到 → 退回 W4 截图路
```

## 视觉 vs 元素 vs API 怎么选

| 情况 | 选哪条 | 原因 |
|---|---|---|
| 原生控件、要读准内容 | 元素 | 准、稳、不受缩放影响 |
| 自绘 / 游戏 / 控件树空一片 | 视觉（W4） | 无障碍树读不到，只能看像素 |
| 表格批量数据（Excel） | API（win32com / openpyxl） | 元素树太碎，有接口就别绕 |
| 又要稳又怕偶发拿不到 | 元素为主 + 视觉兜底 | 元素失败时回退，整体更稳 |
