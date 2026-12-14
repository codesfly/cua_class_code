"""第 6 周 · DeepSeek 自动上下文缓存与输入/输出综合成本核算演示。

模型与计费说明（默认演示模型 deepseek-flash，实际单价与模型名以服务商当日官方计费页与个人账户可用模型列表为准）：
  - DeepSeek Context Caching 默认启用，程序保持稳定前缀并读取 usage 中的
    prompt_cache_hit_tokens / prompt_cache_miss_tokens / completion_tokens；
  - 核算成本必须同时计入输入（未命中 + 命中折扣）与输出 token（输出单价通常显著高于输入）；
  - 本脚本默认给出相对单价权重与可配置单价，真实扣费以服务商官方账单为准（billing: not_measured）。
"""
from __future__ import annotations


class CostMeter:
    def __init__(
        self,
        cache_hit_ratio: float = 0.1,
        output_ratio: float = 4.0,
        *,
        model: str = "deepseek-flash",
    ) -> None:
        if cache_hit_ratio < 0 or output_ratio < 0:
            raise ValueError("费率倍率不能为负数")
        self.model = model
        self.cache_hit_ratio = cache_hit_ratio
        self.output_ratio = output_ratio
        self.calls = 0
        self.miss = 0
        self.hit = 0
        self.output = 0

    def add(self, miss: int = 0, hit: int = 0, output: int = 0) -> None:
        if miss < 0 or hit < 0 or output < 0:
            raise ValueError("token 数量不能为负数")
        self.calls += 1
        self.miss += miss
        self.hit += hit
        self.output += output

    @property
    def hit_rate(self) -> float:
        total_input = self.hit + self.miss
        return self.hit / total_input if total_input else 0.0

    @property
    def relative_input_cost(self) -> float:
        """以 1 个未命中输入 token = 1.0 为基准的相对输入成本。"""
        return self.miss + self.hit * self.cache_hit_ratio

    @property
    def relative_output_cost(self) -> float:
        """以 1 个未命中输入 token = 1.0 为基准的相对输出成本。"""
        return self.output * self.output_ratio

    @property
    def relative_total_cost(self) -> float:
        """同时计入输入（未命中 + 缓存命中）与输出 token 的综合相对成本。"""
        return self.relative_input_cost + self.relative_output_cost

    @property
    def relative_cost(self) -> float:
        """向后兼容别名：返回包含输入与输出的综合相对成本。"""
        return self.relative_total_cost

    def summary(self) -> str:
        total_input = self.hit + self.miss
        baseline_total = total_input + self.relative_output_cost
        saving = 1 - self.relative_total_cost / baseline_total if baseline_total else 0.0
        return (
            f"模型 {self.model}｜{self.calls} 次调用｜"
            f"输入未命中 {self.miss} + 命中 {self.hit}（命中率 {self.hit_rate:.0%}）｜输出 {self.output}\n"
            f"相对输入成本 {self.relative_input_cost:,.1f} + 相对输出成本 {self.relative_output_cost:,.1f}"
            f" = 综合成本 {self.relative_total_cost:,.1f}/{baseline_total:,.1f}（相对无缓存约省 {saving:.0%}；真实扣费以服务商账单为准）"
        )


if __name__ == "__main__":
    meter = CostMeter()
    meter.add(miss=9500, output=300)
    for _ in range(4):
        meter.add(miss=1500, hit=8000, output=300)
    print(meter.summary())
    print("\n核算要点：稳定前缀放前面、新观察追加末尾；核算必须同时算输入与输出，并以官方账单核对。")
