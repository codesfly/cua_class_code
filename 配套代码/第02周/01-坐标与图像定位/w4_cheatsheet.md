# W4 语法速查 · pyautogui 实战 + 跨平台坑

鼠键控制、找图、DPI / Retina、等待重试、中文粘贴各留一例，随时翻查。

```python
import sys, time
import pyautogui

# ── 鼠键控制：移动 / 拖拽 / 滚动 / 修饰键 ──
pyautogui.moveTo(400, 300, duration=0.4)        # 平滑移动（duration 让它可见也更像真人）
pyautogui.dragTo(600, 300, duration=0.4)        # 按住拖拽
pyautogui.scroll(-300)                          # 向下滚（负数）
pyautogui.click(button="right")                 # 右键
pyautogui.doubleClick()                         # 双击
with pyautogui.hold("ctrl"):                    # 按住 ctrl 再点（多选）
    pyautogui.click(500, 400)
    pyautogui.click(500, 450)

# ── 找图定位：比固定坐标稳，但对缩放 / 主题 / 分辨率敏感 ──
box = pyautogui.locateOnScreen("save_btn.png", confidence=0.9,
                               region=(0, 0, 800, 600))   # region 缩范围，更快更准
# 注意：confidence= 需先 pip install opencv-python；不装这个参数会直接报错。
# 模板图要在“目标机器、目标缩放”下截，跨机器 / 跨缩放复用常失效。
if box:
    pyautogui.click(pyautogui.center(box))

# ── DPI 缩放（坐标偏移的常见原因）──
if sys.platform == "win32":
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(2)   # Windows：开 DPI 感知，坐标才和系统一致
# macOS Retina：截图是逻辑分辨率的整数倍；找图后把坐标按比例缩回逻辑像素再点
scale = pyautogui.screenshot().width / pyautogui.size().width   # =1 普通屏，=2 Retina

# ── 等待 + 重试（真实界面有加载时间，别写死固定等待秒数）──
def wait_for(image, timeout=10, confidence=0.9):
    end = time.time() + timeout
    while time.time() < end:
        box = pyautogui.locateOnScreen(image, confidence=confidence)
        if box:
            return pyautogui.center(box)
        time.sleep(0.5)
    return None

# ── 中文输入：write 不支持中文，走剪贴板 ──
import pyperclip
MOD = "command" if sys.platform == "darwin" else "ctrl"   # 跨平台修饰键
pyperclip.copy("你好，世界")            # Linux 沙箱首次需 sudo apt install xclip
pyautogui.hotkey(MOD, "v")             # mac 用 command+v，其它 ctrl+v
```

> 上面 `wait_for` / `click_image` / `paste` / DPI 初始化已封装进 `autogui_kit.py`，
> 业务脚本直接 `import autogui_kit as kit` 复用，后续每周都用它。

## 三平台「跑了没反应」速查

| 现象 | 平台 | 原因 → 处理 |
|---|---|---|
| 脚本跑了但鼠标不动 | macOS | 没在「辅助功能」授权运行脚本的程序 → 去系统设置勾上 |
| 点击整体偏移 | Win / mac | DPI / Retina 未处理 → Win 开 DPI 感知、mac 按比例换算 |
| 完全不动 | Linux | 桌面是 Wayland → 切 Xorg；沙箱里不动 → compose 漏设 `PIXELFLUX_WAYLAND=false` |
| 控制不了某个窗口 | Windows | 那是管理员窗口 → 脚本以管理员身份运行 |
| 中文乱码 / 没贴上 | 通用 | 用 `paste`（剪贴板）而非 `write`；Linux 缺 `xclip` |
