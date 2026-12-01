"""W14 · W10 Agent 的加固版 —— 动作后校验 + 失败诊断树 + 带抖动退避重试 + 可选拟人化。

核心判断：**桌面 Agent 先稳、再像人**。失败主要来自「不稳」（时序、状态、假成功），
不是「被识别」。四件套按地基到房顶的顺序：

  ① 动作后校验 verify_action()   —— 校「结果状态」，不是「动作发出」（W10 verify 占位的兑现）
  ② 失败诊断树 diagnose()        —— 弹窗 / 未加载 / 界面变 / 歧义 / 确定失败，各有各的回退
  ③ 重试 retry_call()            —— 仅对白名单瞬时异常做带抖动指数退避；确定性与编码错误立刻停
  ④ 拟人化 human_delay()          —— 有上界保护的高斯间隔，可选；**不是银弹**

跑法：
  python w14_robust_agent.py --demo            # 本地零依赖：仿真「翻车→诊断→重试救回」全过程
  python w14_robust_agent.py --demo --humanize # 看拟人化间隔的效果（会慢一点，这正是代价）

依赖见同目录 requirements.txt（纯标准库，建议在 .venv 运行）。法律边界同 W7：只对自己有权操作的软件与账号用。
"""
from __future__ import annotations

import argparse
import random
import sys
import time


DEFAULT_RETRYABLE_EXCEPTIONS: tuple[type[Exception], ...] = (
    TimeoutError,
    ConnectionError,
    OSError,
)


# ── ① 动作后校验：发出动作 ≠ 动作生效 ────────────────────────────────

def verify_action(check_fn, desc: str) -> bool:
    """执行后校验结果状态（元素出现 / 值变了 / 没弹错误框）。

    check_fn: 无参函数，返回 True=预期状态达成。真实版里它可能是
    「读元素树确认对话框标题」「重新截图找确认文案」——校的是世界，不是意图。
    """
    ok = bool(check_fn())
    print(f"    [verify] {desc} → {'生效 ✓' if ok else '没生效 ✗（假成功被抓住了）'}")
    return ok


# ── ② 失败诊断树：先分类，再决定怎么办 ───────────────────────────────

# 失败类型 → (该不该重试, 回退动作说明)
DIAGNOSIS = {
    "popup":      (True,  "先关弹窗（Esc / 关闭按钮），再重做上一步"),
    "not_loaded": (True,  "等一拍再看（加载慢是瞬时问题）"),
    "ui_changed": (False, "界面改版：停下报告，让人更新定位（重试没用）"),
    "ambiguous":  (False, "有歧义：停下问清楚再动（W16 澄清回合）"),
    "hard_fail":  (False, "确定性失败（密码错 / 权限没了）：立刻停，别撞十遍"),
}


def diagnose(symptom: str) -> tuple[bool, str]:
    """把「失败了」变成「哪类失败」——这一步不做，重试就是盲赌。"""
    retryable, action = DIAGNOSIS.get(symptom, (False, "未知失败：保守处理，停下报告"))
    print(f"    [diagnose] {symptom} → {'可重试' if retryable else '不可重试'}｜回退：{action}")
    return retryable, action


# ── ③ 重试：仅对瞬时异常带抖动指数退避，确定性与代码错误立刻停 ────────

class Deterministic(Exception):
    """确定性失败：重试也不会好（密码错 / 元素永久消失 / 界面改版）。"""


def retry_call(
    fn,
    attempts: int = 3,
    base_delay: float = 0.5,
    *,
    retryable_exceptions: tuple[type[Exception], ...] = DEFAULT_RETRYABLE_EXCEPTIONS,
    jitter: float = 0.2,
    sleep_fn=time.sleep,
):
    """带随机抖动的指数退避重试。

    - attempts 必须 >= 1，否则直接抛 ValueError；
    - Deterministic 与非白名单异常（如 TypeError / ValueError）立刻上抛，不盲目重试；
    - 仅 retryable_exceptions 内的瞬时异常按 base_delay * 2^(i-1) * (1 + U(0, jitter)) 退避。
    """
    if isinstance(attempts, bool) or attempts < 1:
        raise ValueError(f"attempts 必须为 >= 1 的整数，收到：{attempts!r}")
    if base_delay < 0 or jitter < 0:
        raise ValueError("base_delay 与 jitter 必须 >= 0")

    last: Exception | None = None
    for i in range(1, attempts + 1):
        try:
            return fn()
        except Deterministic:
            raise
        except retryable_exceptions as exc:
            last = exc
            if i < attempts:
                backoff = base_delay * (2 ** (i - 1))
                delay = backoff * (1.0 + random.uniform(0.0, jitter))
                print(f"    [retry] 第 {i} 次失败（{exc}），{delay:.2f}s 后重试")
                sleep_fn(delay)
    raise RuntimeError(f"重试 {attempts} 次仍失败：{last}") from last


# ── ④ 拟人化：可选、有代价、不是银弹 ─────────────────────────────────

def human_delay(enabled: bool, mean: float = 0.6, std: float = 0.2, *, sleep_fn=time.sleep) -> float:
    """操作间有上下界保护的高斯延迟。按需开启，测试中默认关闭。"""
    if not enabled:
        return 0.0
    upper = max(0.05, mean + 3.0 * std)
    delay = min(max(0.05, random.gauss(mean, std)), upper)
    sleep_fn(delay)
    return delay


# ── demo：一次「翻车 → 诊断 → 重试救回 / 果断停」的完整过程 ─────────────

def demo(humanize: bool) -> None:
    print("── 步骤 1：点「导出」按钮（前两次赶上页面没加载完，第三次成）──")
    state = {"tries": 0}

    def click_export():
        human_delay(humanize)
        state["tries"] += 1
        if state["tries"] < 3:
            diagnose("not_loaded")
            raise TimeoutError("导出按钮还没出现")
        print("    [action] 点击「导出」")
        return True

    retry_call(click_export)
    verify_action(lambda: True, "导出对话框已出现")

    print("\n── 步骤 2：动作后校验抓「假成功」（点了保存、其实没保存上）──")
    if not verify_action(lambda: False, "文件已出现在目标目录"):
        retryable, _ = diagnose("popup")
        if retryable:
            print("    [action] 关掉挡路弹窗，重做保存")
            verify_action(lambda: True, "文件已出现在目标目录")

    print("\n── 步骤 3：确定性失败不重试（密码错，撞十遍也不会对）──")

    def login_wrong_password():
        diagnose("hard_fail")
        raise Deterministic("密码错误")

    try:
        retry_call(login_wrong_password)
    except Deterministic as exc:
        print(f"    [stop] {exc}——立刻停下报告，不浪费重试（这就是该/不该的分界）")

    print("\n[ok] 四件套走完：校验抓假成功、诊断分类、瞬时重试救回、确定性果断停。")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="W14 加固版 Agent demo（校验/诊断/重试/拟人化）")
    parser.add_argument("--demo", action="store_true", help="本地零依赖仿真跑一遍四件套")
    parser.add_argument("--humanize", action="store_true", help="开拟人化间隔（感受它的代价）")
    args = parser.parse_args(argv)
    if not args.demo:
        print("[skip] 真实加固效果要沙箱连跑对比；先跑 --demo 看四件套怎么配合。")
        return 0
    demo(args.humanize)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
