# w4_demo.py：用 autogui_kit 演示「等待 → 重试点击 → 中文粘贴」
# 在隔离桌面容器终端运行（首次需执行 sudo apt-get install -y xclip 与 /config/cua-venv/bin/python -m pip install pyautogui==0.9.54 pillow pyperclip）：
#   /config/cua-venv/bin/python w4_demo.py
# 运行后 2 秒内把焦点切到一个文本窗口
import time

import autogui_kit as kit


def main():
    kit.init()                      # 急停 + 步间停顿 + Windows DPI 感知

    # 1) 中文粘贴：pyautogui.write 不支持中文，走剪贴板（kit.paste 封装了跨平台 ctrl/command+v）
    kit.paste("自动化测试：今天要买牛奶、还信用卡\n（这行是 autogui_kit.paste 贴进来的）")
    print("已粘贴一段中文到当前焦点窗口。")

    # 2) 等图 + 重试点击：真实用法要先截一张目标按钮图（在目标机器、目标缩放下截）。
    #    这里故意用一张不存在的图，演示「找不到也不会崩、会重试后返回 False」：
    ok = kit.click_image("save_btn.png", timeout=3, retries=1)
    print("点击 save_btn.png：",
          "成功" if ok else "没找到（正常：这是演示重试兜底，换成你的真实按钮图即可）")


if __name__ == "__main__":
    time.sleep(2)                   # 留 2 秒切到目标窗口
    main()
