"""第 1 周 02 兼容入口：复用 01-工作台与沙箱/show_cursor.py，避免两份目录重复维护相同实现。"""
from __future__ import annotations

from pathlib import Path
import runpy
import sys


def main() -> None:
    target = Path(__file__).resolve().parent.parent / "01-工作台与沙箱" / "show_cursor.py"
    if not target.is_file():
        print(f"[停] 未找到统一实现：{target}", file=sys.stderr)
        raise SystemExit(1)
    runpy.run_path(str(target), run_name="__main__")


if __name__ == "__main__":
    main()
