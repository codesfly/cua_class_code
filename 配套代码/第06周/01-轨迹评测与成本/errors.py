"""W15 · 错误处理三层结构 + 熔断（教案 §1 的可跑版）。

同一个错误，三类受众三种信息：
  - 用户消息 user_msg：清楚、可行动（「登录过期，请重新扫码」），不暴露堆栈
  - 错误码 code：机器可读，便于分类统计（AUTH_EXPIRED / SOURCE_TIMEOUT）
  - 完整链 __cause__：给日志 / debug（在最终处理点记一次，别 log-and-throw）

熔断 Breaker：一个源连续失败到阈值就「熔断」——本轮不再试它，把时间留给能跑的源。

跑法：python errors.py   （自演示：三层信息 + 熔断跳过）
"""
from __future__ import annotations


class SourceError(Exception):
    """分层错误：code 给机器、user_msg 给人、__cause__ 给日志。"""

    def __init__(self, code: str, user_msg: str, cause: Exception | None = None):
        super().__init__(f"{code}: {user_msg}")
        self.code = code            # 机器可读：SOURCE_TIMEOUT
        self.user_msg = user_msg    # 给人看：xx 源超时，稍后重试
        self.__cause__ = cause      # 完整链：给日志


class Breaker:
    """连续失败到阈值就熔断，本轮不再试——止损，不是惩罚。"""

    def __init__(self, threshold: int = 3):
        self.fails: dict[str, int] = {}
        self.th = threshold

    def allow(self, name: str) -> bool:
        return self.fails.get(name, 0) < self.th

    def record(self, name: str, ok: bool) -> None:
        self.fails[name] = 0 if ok else self.fails.get(name, 0) + 1


if __name__ == "__main__":
    # 三层信息各取所需
    try:
        try:
            raise TimeoutError("connect timeout after 30s")   # 底层真实异常
        except TimeoutError as exc:
            raise SourceError("SOURCE_TIMEOUT", "mail 源超时，稍后自动重试", cause=exc) from exc
    except SourceError as e:
        print(f"给用户看：{e.user_msg}")
        print(f"给统计留：{e.code}")
        print(f"给日志留：{e!r} ← caused by {e.__cause__!r}")

    # 熔断：连续失败 3 次后本轮直接跳过
    br = Breaker(threshold=3)
    for attempt in range(1, 6):
        if not br.allow("social"):
            print(f"第 {attempt} 次：social 已熔断，本轮跳过（不再浪费时间）")
            continue
        print(f"第 {attempt} 次：尝试 social …失败")
        br.record("social", ok=False)
