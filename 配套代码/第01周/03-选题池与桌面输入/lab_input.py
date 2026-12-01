"""在 Linux 容器中打开独立练习窗口，手动或用真实键盘事件输入。
这里只教执行与回读；使用本程序控件坐标，不代表已经实现通用视觉定位。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


def _in_container() -> bool:
    return Path("/.dockerenv").exists() or Path("/run/.containerenv").exists()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["manual", "auto", "stop"], default="manual")
    parser.add_argument("--text", default="T-P001")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--close-after-result", action="store_true")
    args = parser.parse_args(argv)
    if not _in_container():
        parser.exit(1, "[停] 本练习只在课程 Linux 容器中运行，不操作宿主桌面。\n")
    if not args.output.parent.is_dir():
        parser.exit(1, f"[停] 输出目录不存在：{args.output.parent}，请先创建目录。\n")
    if args.output.exists():
        parser.exit(1, "[停] 输出已存在，请使用新的证据文件名。\n")
    if not args.text or not args.text.isascii() or not all(c.isalnum() or c in "-_ " for c in args.text):
        parser.exit(1, "[停] 本周只用 ASCII 字母、数字、空格、连字符和下划线；中文输入留到 W4。\n")
    import tkinter as tk
    root = tk.Tk()
    root.title("CUA course input lab")
    root.geometry("620x240+100+100")
    tk.Label(root, text="Type the task ID, then choose Verify. Esc stops the task.").pack(pady=12)
    entry = tk.Entry(root, width=45)
    entry.pack(pady=10)
    status = tk.StringVar(value="Waiting")
    tk.Label(root, textvariable=status).pack()
    state: dict[str, bool | int] = {"finished": False, "exit": 1}

    def finish(result: str) -> None:
        if state["finished"]:
            return
        state["finished"] = True
        record = {"mode": args.mode, "expected": args.text, "actual": entry.get(), "status": result}
        try:
            with args.output.open("x", encoding="utf-8") as handle:
                json.dump(record, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except OSError as error:
            print(f"[停] 证据写入失败：{error}", flush=True)
            root.after(50, root.destroy)
            return
        state["exit"] = 0 if result == "verified" else 2
        status.set(result)
        print(json.dumps(record, ensure_ascii=False), flush=True)
        if args.close_after_result:
            root.after(300, root.destroy)

    def verify() -> None:
        finish("verified" if entry.get() == args.text else "mismatch")

    tk.Button(root, text="Verify", command=verify).pack(pady=8)
    root.bind("<Escape>", lambda event: finish("stopped"))

    def close() -> None:
        finish("stopped")
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close)

    def automate() -> None:
        if state["finished"]:
            return
        try:
            import pyautogui
        except Exception as error:
            print(f"[停] 桌面依赖不可用：{error}", flush=True)
            finish("error")
            return
        try:
            pyautogui.FAILSAFE = True
            pyautogui.PAUSE = 0.2
            root.update_idletasks()
            if args.mode == "stop":
                # 这是实际触发急停；不关闭 FAILSAFE，也不把异常放进重试循环。
                pyautogui.moveTo(0, 0)
                pyautogui.write(args.text)
            else:
                pyautogui.click(entry.winfo_rootx() + 20, entry.winfo_rooty() + 10)
                pyautogui.write(args.text, interval=0.08)
                root.after(300, verify)
        except pyautogui.FailSafeException:
            finish("stopped")
        except Exception as error:
            print(f"[停] 输入失败：{type(error).__name__}: {error}", flush=True)
            finish("error")

    root.after(200, entry.focus_force)
    if args.mode != "manual":
        print("3 秒后在当前练习窗口操作；请勿切换沙箱窗口。", flush=True)
        root.after(3000, automate)
    root.after(60000, lambda: (finish("timeout"), root.destroy()))
    root.mainloop()
    return int(state["exit"])


if __name__ == "__main__":
    sys.exit(main())
