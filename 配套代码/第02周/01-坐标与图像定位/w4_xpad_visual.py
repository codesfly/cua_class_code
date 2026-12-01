# w4_xpad_visual.py —— 桌面便签读取「视觉 / 坐标版」(W4 扩展对照)，W5 元素版的前身
#
# 取法：找图定位 xpad 便签 → 点进去 → 全选复制 → 读剪贴板，拿到便签文本。
# 这是「截图 + pyautogui」纯视觉路：靠屏幕像素定位、靠键盘操作，再用剪贴板取字。
#
# 对照 W5 的 w5_linux_atspi.py 与贯穿项目 desktop_probe.py（直接读 AT-SPI 控件树）：
#   本版依赖屏幕像素——换分辨率 / 主题 / 窗口位置，找图就可能失灵。
#   这正是 W5 改用元素级的动机：认「控件」不认「像素」，换了环境也不偏。
#
# 沙箱准备：`sudo apt install -y xpad xclip scrot` → `xpad &` 贴一张便签
#          → 按你当前屏幕截一张便签锚点图 xpad_note.png，放同目录。
import time

import pyautogui
import pyperclip

import autogui_kit as kit


def read_xpad_note(anchor_image: str = "xpad_note.png"):
    """视觉版读便签：找到便签 → 点进去 → 全选复制 → 返回剪贴板文本（找不到返回 None）。"""
    pos = kit.wait_for(anchor_image, timeout=5)
    if pos is None:
        print("没找到 xpad 便签——先 `xpad &` 贴一张便签，"
              "并按当前屏幕截一张 xpad_note.png 当锚点（换了缩放要重截）。")
        return None

    pyperclip.copy("")                      # 先清空剪贴板，避免读到上一次的旧内容
    pyautogui.click(pos)                    # 点进便签
    time.sleep(0.3)
    pyautogui.hotkey(kit.MOD, "a")          # 全选
    pyautogui.hotkey(kit.MOD, "c")          # 复制
    time.sleep(0.3)
    return pyperclip.paste().strip()


def main():
    kit.init()
    text = read_xpad_note()
    if not text:
        return
    print("便签内容（视觉版取到）：")
    print(text)
    # 对照思路：W5 起改用 AT-SPI 直接读控件树（见 W05/w5_linux_atspi.py 与贯穿项目 desktop_probe.py），减少对像素坐标的依赖。


if __name__ == "__main__":
    time.sleep(2)                           # 留 2 秒切到沙箱桌面
    main()
