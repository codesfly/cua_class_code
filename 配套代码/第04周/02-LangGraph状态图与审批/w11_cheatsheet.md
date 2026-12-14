# 第 4 周速查 · LangGraph 1.x

## 图结构

```text
START → think ──有动作──→ execute → think
               └─完成──→ END
```

- State：可序列化数据。
- Node：读取 state，返回局部更新。
- Edge：根据 state 路由。
- Checkpointer：按 thread 保存 checkpoint。

## 中断与恢复

```python
approved = interrupt({"action": action, "ask": "确认？"})

config = {"configurable": {"thread_id": "run-001"}}
result = app.invoke(initial_state, config)
result = app.invoke(Command(resume=True), config)
```

恢复语义：节点从头重放，`Command(resume=...)` 的值成为 `interrupt()` 返回值。interrupt 前的副作用必须幂等，或移动到它之后。

## Checkpointer

| 后端 | 用途 | 能否跨进程 |
|---|---|---|
| `InMemorySaver` | 单元测试、课堂 demo | 否 |
| SQLite | 本地持久化 | 是 |
| Postgres | 多实例生产 | 是 |

同一次运行始终复用同一个 `thread_id`。

## 安全策略

- allow：查看、滚动、等待。
- ask：删除、支付、发送、发布、提交凭证。
- deny：读取密钥、关闭安全、删审计、未知动作。
- 人工拒绝必须写回 state。

## 步数边界

动作成功或拒绝后再 `steps += 1`。`max_steps=1` 应执行一次而不是零次。

## 发布前

```bash
python w11_agent_graph.py --demo
python -m pytest -q test_w11_agent_graph.py
```

版本与语义复核：[Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) / [Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)。
