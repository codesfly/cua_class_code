# 第 4 周 · LangGraph 状态图、人工审批与恢复 · 配套实操

> 对应第 4 周第 05 节，主线作业见 第 4 周综合作业。能力主线：审批针对特定内容摘要和任务编号，跨进程恢复后也不能重复执行副作用。

## 前置与运行位置

已运行 `workflow` 生成 `package.json`；宿主机 `.venv` 已安装 `langgraph` 与 `langgraph-checkpoint-sqlite`。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 首次复制项目、安装依赖并初始化。重开终端先回第 1 周建立的学员仓库 `$HOME/cua-camp`；宿主机脚本使用 `.venv/bin/python`，桌面命令只在隔离桌面容器执行。

## 本周主文件

[贯穿项目/graph_review.py](../../../实战案例/05-IP工作助手/graph_review.py)。日常实验在学员仓库 `lessons/ip_assistant/` 副本上运行，不直接修改课程母本文件；同目录 `w11_agent_graph.py` 保留作分级语义审批与幂等台账扩展参考。

## 运行

```bash
.venv/bin/python lessons/ip_assistant/graph_review.py --workdir outputs/ip-run --task REVIEW-01
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run status
```

预期：第一条打印 `waiting` 与 64 位 SHA-256 `hash` 后退出；在新终端核对 `package.json` 原文并带上该 `hash` 恢复审批。批准后写入唯一一条本地 `receipts` 收据，拒绝则不写收据；错 `hash`、改动 `package.json` 内容、未知任务或重复恢复均报错退出 `1`。

预期失败的命令退出 `1` 后仍要检查数据库记录；不要把后一条查询命令的退出码 `0` 记混到拦截命令上。每次审批的 `hash` 均从当次 `waiting` 输出取得，不填旧值。

## 自主修改与验收

为第二个任务选择 `reject` 拒绝，对比 `approval` 与 `receipts` 两张表的差异；为第三个任务发起等待后临时修改 `package.json`，保留旧摘要审批被拒的记录并用备份原样还原。

提交要求统一见 第 4 周综合作业：按个人题面在 `outputs/v-run` 完成 `approve`、`reject`、`stale` 三分支审批（测完 `stale` 后将 `outputs/v-run/package.json` 还原），用精确路径一并提交 `outputs/v-run/item.json`、`outputs/v-run/run.json`、`outputs/v-run/package.json` 与 `outputs/v-run/approval.sqlite`，配合自写 `my_agent.py`、本周 3 张查证卡 `content/week4-cards.csv` 和 4 小节 `evidence/week4.md`（含 AI 使用台账），运行 `grade.py --repo . --week 4` 自查。

## 排错顺序

1. 核对当前目录、项目副本、Python 路径和本周前置文件。
2. 对照日志区分定位失败、任务身份不符、权限或内容变化、后置验证失败。
3. 只修当前原因，以新运行结果复验；不能删除校验、关闭急停或手工修改通过状态。

技术参考：[LangGraph Interrupts 官方文档](https://docs.langchain.com/oss/python/langgraph/interrupts)。
