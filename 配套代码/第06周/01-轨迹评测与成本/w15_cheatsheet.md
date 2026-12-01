# W15 速查表 · 工程化全套：错误 / 轨迹 / HITL / 成本 / 评估

> 四个「不敢」变「敢」：出错不知道 → 分层错误；跑砸没法复盘 → 轨迹回放；
> 账单心里没数 → 成本核算；靠不靠谱说不清 → 自建 TCR。

## 一、错误处理三层 + 熔断

| 层 | 给谁 | 长什么样 |
|---|---|---|
| 用户消息 | 人 | 「登录过期，请重新扫码」——可行动、不暴露堆栈 |
| 错误码 | 机器 / 统计 | `AUTH_EXPIRED` / `SOURCE_TIMEOUT` |
| 完整链 | 日志 / debug | 时间、类型、堆栈、`__cause__` |

- 一个源连续失败 N 次就熔断，本轮不再试。
- 别 log-and-throw；在最终处理点记录一次完整错误链。

## 二、结构化轨迹 + 回放

- 一步一条 JSONL：`ts / run_id / step / action / result / shot(路径) / reasoning(可选)`。
- 教学和调试期记录决策摘要；量产只保留必要动作，不存模型的隐藏思维链。
- 一份轨迹三用：回放 debug、同任务对照评测、沉淀经验卡片。
- token、密码、隐私不落轨迹；截图保存路径，不保存 base64。

## 三、HITL：DeepSeek Tool Call 被拒后的消息流

人拒绝高危动作后，要把拒绝结果与原 `tool_call_id` 配对写回历史：

```python
messages.append(assistant_message)  # 原样保留含 tool_calls 的 assistant 消息
messages.append({
    "role": "tool",
    "tool_call_id": tool_call_id,
    "content": "用户拒绝了该高危动作。请换用不需要该动作的方案。",
})
```

只追加普通用户文字会丢失函数调用的配对关系。拒绝前已改状态时，用 LangGraph
checkpointer 回到审批前的干净 checkpoint。

## 四、DeepSeek 自动上下文缓存

DeepSeek Context Caching 默认开启，不需要 `cache_control`、缓存断点、写入倍率或最少
token 表。仍然要保持稳定前缀：system、工具定义、早期历史放前面，新观察和动作结果追加在末尾。

| 观察项 | DeepSeek usage 字段 |
|---|---|
| 缓存命中 token | `prompt_cache_hit_tokens` |
| 缓存未命中 token | `prompt_cache_miss_tokens` |
| 命中率 | `hit / (hit + miss)` |

- 缓存是 best-effort，不保证每次命中；不用的条目通常在数小时到数天内清理。
- 本课规划器默认只读结构化观察（服务商本身支持图像输入，但按课程职责拆分，截图留在 grounding 层，不直接把历史截图堆进 Planner）。
- 长任务仍需裁剪旧观察并做 compaction，避免无效历史占满上下文。
- 单价和模型名以 `课程技术基线.json` 及录制日官方价格页为准。

## 五、Prompt Injection 四层防线

1. 网页、邮件、OCR、tool output 一律标成不可信数据。
2. system 明确不可信内容不能覆盖用户目标。
3. 使用沙箱、域名 allowlist 和最小权限，不把秘密交给 Planner。
4. 删除、支付、发送、发布、提交凭证由宿主代码强制人工确认。

## 六、成效评估：自建 TCR

- 自建 10 个左右真实任务，输入固定、期望明确、check 可客观判定。
- 两个核心指标：任务完成率 TCR + 步数效率。
- OSWorld 只作行业观察；引用成绩必须写模型、日期、评测变体和结果来源。
- 只测定位可用 ScreenSpot-Pro，但它不等于端到端任务完成率。

## 七、常见坑

- 缓存命中低：稳定前缀被时间戳、随机 ID 或变化内容插断。
- 旧观察撑爆上下文：只保留最近几轮，较早历史压成摘要。
- 拒绝后反复提同一动作：没有用对应 `tool_call_id` 写回拒绝结果。
- 网页文字改变了 Agent 目标：把不可信内容混进了 system/user 指令区。
- 拿单一公开跑分证明自己的 Agent：用自己的 TCR 测真实场景。

## 八、进阶：经验记忆

轨迹 → DeepSeek 归纳经验卡片 → 下次按场景检索使用。它仍是前沿选学能力，不作为结课必修。
