# Agent 框架选型卡（基线同步：2026-11-07，对齐 `课程技术基线.json`）

本表是筛选问题，不是热度榜。模型运行基线为 `deepseek-flash`（见 `课程技术基线.json`）；厂商专有 SDK 只作架构对比。

| 方案 | 适合 | 核心风险 | DeepSeek 接入 |
|---|---|---|---|
| 手写循环 | 简单、可控、依赖少 | 持久化和恢复自建 | 官方兼容 API |
| LangGraph 1.2.x | 显式流程、HITL、持久化 | 状态与副作用设计 | 自定义模型节点 |
| Pydantic AI | 类型化工具与输出 | 复杂流程另行编排 | 核对当前 provider |
| CrewAI | 多角色快速原型 | 深度控制需实测 | 核对当前 provider |
| 厂商 Agent SDK | 绑定对应云与运行时 | 平台与模型耦合 | 不作为课程依赖 |
| Microsoft Agent Framework | 企业工作流方向 | 当前 public preview | PoC 后再选型 |

六个必问：流程控制、HITL、持久化、模型协议、可观测性、数据与部署边界。

## 已纠正的旧结论

- Microsoft 官方称 Agent Framework 是 AutoGen 与 Semantic Kernel 的直接后继。
- 截至核验日，官方状态仍是 **public preview**；不要写成“2026-04 GA”。
- 不在缺少一手依据时断言 AutoGen 已进入维护模式；迁移决策以官方迁移指南和仓库状态为准。

## 一手来源

- [LangGraph releases](https://github.com/langchain-ai/langgraph/releases)
- [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- [Microsoft Agent Framework overview](https://learn.microsoft.com/en-us/agent-framework/overview/)

发布前更新核验日期；状态变化只改这张卡和 `课程技术基线.json`，不要在多份课件散落版本号。
