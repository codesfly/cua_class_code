# W11 · 状态图、人工审批与恢复 · 配套实操

> 对应 6 周课第 4 周（07–10 节），主线作业见 第 4 周综合作业。能力主线：审批针对特定内容和任务，跨进程恢复后也不能重复执行。

## 前置与运行位置

完成 workflow 得到 package；依赖 LangGraph 与 SQLite 检查点包。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 首次复制项目、安装依赖并初始化。重开终端先回 W1 学员仓库；宿主用 `.venv/bin/python`，桌面命令只在容器执行。

## 本周主文件

[贯穿项目/graph_review.py](../../../实战案例/05-IP工作助手/graph_review.py)。本周源码在学员 `lessons/ip_assistant/` 副本中编辑，不直接改课程原文件。旧扩展参考脚本保留在同目录供对照，当前必做以本页为准。

## 运行



```bash
.venv/bin/python lessons/ip_assistant/graph_review.py --workdir outputs/ip-run --task REVIEW-01
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run status
```

预期：第一条打印 waiting 与 hash；按项目 README 在新终端审核恢复。批准有一条本地收据，拒绝没有；错 hash、改内容、未知或重复恢复停止。

期望失败的命令退出 1 后仍要检查输出文件或数据库；不要把后一条成功命令的退出码记到前一条。重跑产物用新的证据名，初始化用新的运行目录；审批 hash 从本次 waiting 输出取得，不填旧值。

## 自主修改与验收

为第二个任务选择 reject，比较数据库里的审批和收据；模拟内容变动后保留拒绝旧摘要的证据。

提交：跨进程暂停恢复、批准/拒绝、过期与重复保护。**6 周课必做**统一见 第 4 周综合作业（按个人题面完成三分支审批并提交 `outputs/v-run/approval.sqlite` 与 4 小节 `evidence/week4.md` 含 AI 使用台账，并以 `grade.py --repo . --week 4` 自查）。课堂模拟、真实本地界面、HTTP 协议夹具和云模型分别注明，缺少的验证照实列出。

## 排错顺序

1. 核对当前目录、项目副本、Python 路径和本周前置文件。
2. 对照日志区分定位失败、任务身份不符、权限或内容变化、后置验证失败。
3. 只修当前原因，以新证据运行复验；不能删除校验、关闭急停或手工修改通过状态。

技术参考：[本周官方资料](https://docs.langchain.com/oss/python/langgraph/interrupts)。
