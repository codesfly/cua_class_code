"""W4 · 跨平台鼠键工具模块 autogui_kit —— 后续每周复用的基础件。

把「不稳定性」封装在一处：等元素出现、失败重试、跨平台修饰键、中文粘贴、
DPI / Retina 缩放校正。业务代码 import 它就行，不用每次重写这些样板。
从这周起，W5/W6/W7 的采集脚本都会复用本模块。

跑前一次性设置（详见 README）：
  - macOS：系统设置 → 隐私与安全性 → 辅助功能，勾上跑脚本的程序，否则鼠键被静默拦截。
  - Windows：本模块 init() 已自动开 DPI 感知，坐标才和系统一致。
  - Linux：需 X11（W1 沙箱 compose 设 PIXELFLUX_WAYLAND=false）；中文粘贴需 apt install xclip。

依赖：pyautogui、pyperclip；找图用 confidence= 需额外 pip install opencv-python。
"""
from __future__ import annotations

from pathlib import Path
import sys
import time

import pyautogui

IS_MAC = sys.platform == "darwin"
IS_WIN = sys.platform == "win32"
MOD = "command" if IS_MAC else "ctrl"      # 跨平台主修饰键（复制 / 粘贴 / 全选）

_retina_scale_cache: float | None = None


def _is_not_found_error(exc: Exception) -> bool:
    return type(exc).__name__ == "ImageNotFoundException"


def init(failsafe: bool = True, pause: float = 0.3) -> None:
    """初始化全局行为：急停、步间停顿、Windows DPI 感知。每个脚本开头调一次。"""
    pyautogui.FAILSAFE = failsafe          # 鼠标甩到左上角 → 急停
    pyautogui.PAUSE = pause                # 每个动作后自动停一下，更稳也更像真人
    if IS_WIN:
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(2)   # Per-Monitor DPI Aware
        except Exception:
            pass                            # 老系统没这个 API，忽略即可


def _retina_scale() -> float:
    """macOS Retina：截图是逻辑分辨率的整数倍。返回 物理/逻辑 比例，用来把坐标缩回去。"""
    global _retina_scale_cache
    if _retina_scale_cache is None:
        if IS_MAC:
            shot_w = pyautogui.screenshot().width
            logical_w = pyautogui.size().width
            _retina_scale_cache = shot_w / logical_w if logical_w else 1.0
        else:
            _retina_scale_cache = 1.0
    return _retina_scale_cache


def _locate(image: str, confidence: float):
    """找图，返回 box 或 None。confidence 需 opencv；区分“未命中”与模板缺失/环境故障。"""
    if not Path(image).is_file():
        raise FileNotFoundError(f"模板图片不存在：{image}")
    try:
        return pyautogui.locateOnScreen(image, confidence=confidence)
    except pyautogui.FailSafeException:
        raise
    except NotImplementedError:
        # 未安装 opencv-python 时，confidence= 参数不可用，退化为精确像素匹配
        pass
    except Exception as exc:
        if _is_not_found_error(exc):
            return None
        if "confidence" not in str(exc).lower() and "opencv" not in str(exc).lower():
            raise
    try:
        return pyautogui.locateOnScreen(image)     # 退化为精确像素匹配
    except pyautogui.FailSafeException:
        raise
    except Exception as exc:
        if _is_not_found_error(exc):
            return None
        raise


def wait_for(image: str, timeout: float = 10, confidence: float = 0.9):
    """轮询等某张图出现，返回中心坐标（已做 Retina 校正）；超时或模板缺失返回 None。"""
    if not Path(image).is_file():
        print(f"[warn] 找不到模板图片：{image}（跳过轮询）")
        return None
    scale = _retina_scale()
    end = time.time() + timeout
    while time.time() < end:
        try:
            box = _locate(image, confidence)
        except pyautogui.FailSafeException:
            raise
        except Exception as exc:
            print(f"[warn] 桌面截图或找图环境异常：{type(exc).__name__}: {exc}")
            return None
        if box:
            cx, cy = pyautogui.center(box)
            return (cx / scale, cy / scale)        # 物理坐标缩回逻辑坐标再点
        time.sleep(0.5)
    return None


def click_image(image: str, timeout: float = 10, retries: int = 2,
                confidence: float = 0.9) -> bool:
    """等图出现再点，失败重试。点到返回 True；始终找不到返回 False（不抛、不中断流程）。"""
    if not Path(image).is_file():
        print(f"[warn] 找不到模板图片：{image}（请先在当前屏幕缩放下截图）")
        return False
    for _ in range(retries + 1):
        pos = wait_for(image, timeout=timeout, confidence=confidence)
        if pos:
            pyautogui.click(pos)
            return True
    return False


def paste(text: str) -> None:
    """跨平台粘贴文本（中文走剪贴板，绕开 pyautogui.write 不支持中文的问题）。"""
    import pyperclip                          # 惰性 import：没装也不影响其它函数
    pyperclip.copy(text)
    time.sleep(0.05)                          # 给系统剪贴板（尤其 Linux X11 xclip）短暂落稳时间
    pyautogui.hotkey(MOD, "v")                # mac 用 command+v，其它 ctrl+v
