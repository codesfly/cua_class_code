# 扩展练习：用 autogui_kit 写一个「等按钮出现 → 重试点击 → 粘贴中文」的脚本
# 在隔离桌面容器终端运行（先准备当前屏幕缩放下的按钮截图 target_btn.png，并确认已装 xclip 与 pyperclip）：
#   /config/cua-venv/bin/python w4_homework.py
import time

import autogui_kit as kit


def main():
    kit.init()                      # 急停 + 步间停顿 + Windows DPI 感知

    # TODO 1: 用 kit.click_image("target_btn.png", timeout=10, retries=2)
    #         等按钮出现并点击；把返回值存进 ok（点到 = True，始终没找到 = False）
    ok = False

    if ok:
        # TODO 2: 按钮点到后，用 kit.paste("……一段含中文的内容……")
        #         把中文粘进输入框（验证 write 不支持中文、paste 能行）
        pass
    else:
        print("没找到按钮：请检查 target_btn.png 是否在当前屏幕与缩放比例下截取。")

    print("完成：点击", "成功" if ok else "失败")


if __name__ == "__main__":
    time.sleep(2)                   # 留 2 秒切到目标窗口
    main()
