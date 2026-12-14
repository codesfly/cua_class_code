# 第 4 周 · 亲手实现最小 Agent 循环 · 配套实操

> 对应第 4 周第 03–04 节（阶段验收），主线作业见 第 4 周综合作业。能力主线：循环必须根据动作后的新观察决定继续、结束或停止。

## 前置与运行位置

已完成第 3 周 HTTP 工具调用协议与第 2 周页面定位回读；`outputs/ip-run` 目录已初始化。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 首次复制项目、安装依赖并初始化。重开终端先回第 1 周建立的学员仓库 `$HOME/cua-camp`；宿主机脚本使用 `.venv/bin/python`，桌面命令只在隔离桌面容器执行。

## 本周主文件

[贯穿项目/project.py](../../../实战案例/05-IP工作助手/project.py)。本周源码在学员仓库 `lessons/ip_assistant/` 副本中新建并编辑 `my_agent.py`，不直接修改课程母本文件；同目录 `w10_mini_agent.py` 保留作双模型桌面扩展参考。

## 运行

```bash
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent --max-steps 1
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent --scenario forbidden
```

预期：正常三步 `verified`；只给 1 步预算时报错停止，触发禁止工具时报错停止；`agent-result.json`（及自写版的 `my-agent-result.json`）不得残留上次成功状态。

预期失败的命令退出 `1` 后仍要检查输出文件；不要把后一条成功命令的退出码记到前一条。重跑产物存入各自的 `private/` 子目录，初始化新测试使用新的运行目录。

## 自主修改与验收

按第 04 节教程分三步亲手重建 `lessons/ip_assistant/my_agent.py`（支持全部 8 种测试场景，禁止调用 `project.agent()`），在同一目录连续验证正常任务、步数上限与假保存；再接入 `http_plan` 本地模拟接口服务，条件具备时在 `outputs/v-run-model` 跑通真实云模型并单列模型、日期与真实 `usage`。

提交要求统一见 第 4 周综合作业：提交自写 `lessons/ip_assistant/my_agent.py`（默认输出 `my-agent-result.json`；已跑真实云模型时一并提交 `outputs/v-run-model/my-agent-result.json`）、个人题面 `outputs/v-run/` 审批记录、本周 3 张查证卡 `content/week4-cards.csv` 及 4 小节 `evidence/week4.md`（含 AI 使用台账），并用 `grade.py --repo . --week 4` 自查。课堂回放、真实本地浏览器、HTTP 模拟接口服务和真实云模型分别如实注明。

## 排错顺序

1. 核对当前目录、项目副本、Python 路径和本周前置文件。
2. 对照日志区分定位失败、任务身份不符、权限或内容变化、后置验证失败。
3. 只修当前原因，以新运行结果复验；不能删除校验、关闭急停或手工修改通过状态。

技术参考：[DeepSeek Tool Calls 官方文档](https://api-docs.deepseek.com/guides/tool_calls/)。
