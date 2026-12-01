# 作业1（历史扩展练习）：补全 TODO 三处，让脚本读坐标清单、逐个安全点击、把成功/失败数写进日志
# 在 W1 沙箱桌面终端跑：/config/cua-venv/bin/python w3_homework.py
from __future__ import annotations

import argparse
from pathlib import Path
import time
import pyautogui

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.3

DEFAULT_POINTS = Path(__file__).resolve().parent / "points.txt"
DEFAULT_LOG = Path(__file__).resolve().parent / "w3_result.log"


def safe_click(x: int, y: int, retries: int = 3, pause: float = 1.0) -> bool:
    for i in range(retries):
        try:
            # TODO 1: 点击坐标 (x, y)（用 pyautogui.click(x, y)），成功就 return True
            pass
        except pyautogui.FailSafeException:
            raise  # 急停立即终止，不能当成普通点击错误重试。
        except Exception as e:
            print(f"第 {i+1} 次点击 ({x},{y}) 失败：{e}")
            time.sleep(pause)
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="读坐标清单、安全点击并写结果日志（练习骨架）")
    parser.add_argument("--points", type=Path, default=DEFAULT_POINTS, help="坐标清单路径")
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG, help="结果日志路径")
    args = parser.parse_args(argv)

    points: list[tuple[int, int]] = []
    with args.points.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            x, y = line.split(",")
            points.append((int(x), int(y)))

    ok, fail = 0, 0
    # TODO 2: 用 for 遍历 points，对每个 (x, y) 调用 safe_click；
    #         成功 ok += 1，失败 fail += 1

    # TODO 3: 用 with args.log.open("a", encoding="utf-8") 把
    #         f"成功 {ok} 个，失败 {fail} 个\n" 追加写进日志
    print(f"完成：成功 {ok}，失败 {fail}")
    return 0


if __name__ == "__main__":
    time.sleep(2)
    raise SystemExit(main())
