# W16 · 综合交付与场景迁移 · 配套实操

> 对应 6 周课第 6 周（05–08 节，结营验收），主线作业见 第 6 周综合作业。能力主线：让别人能够复现，并证明通用能力能换到新的业务任务。

## 前置与运行位置

完成前四阶段，使用干净目录重建；保留原 IP 项目作为对照。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 首次复制项目、安装依赖并初始化。重开终端先回 W1 学员仓库；宿主用 `.venv/bin/python`，桌面命令只在容器执行。

## 本周主文件

[贯穿项目/README.md](../../../实战案例/05-IP工作助手/README.md)。本周源码在学员 `lessons/ip_assistant/` 副本中编辑，不直接改课程原文件。旧扩展参考脚本保留在同目录供对照，当前必做以本页为准。

## 运行



```bash
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/document-run init --domain documents
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/document-run workflow
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/document-run agent
.venv/bin/python lessons/ip_assistant/verify_project.py
```

预期：DOC001 走通同一浏览器执行与验证能力；另交自己改动的业务规则。全套测试结果必须注明依赖、系统与模拟/真实范围。

期望失败的命令退出 1 后仍要检查输出文件或数据库；不要把后一条成功命令的退出码记到前一条。重跑产物用新的证据名，初始化用新的运行目录；审批 hash 从本次 waiting 输出取得，不填旧值。

## 自主修改与验收

将自己的一个非自媒体任务接进项目，明确一个新增字段或处理规则，实际跑成功与失败两条路径。

提交：复现包、路演、迁移运行、故障证据与待验证清单。**6 周课必做**统一见 第 6 周综合作业（提交干净复现证据、`evidence/migration.json`、`outputs/w16-real-model/agent-result.json` 与 4 小节 `evidence/week6.md` 含 AI 使用台账，并以 `grade.py --repo . --week 6` 自查）。课堂模拟、真实本地界面、HTTP 协议夹具和云模型分别注明，缺少的验证照实列出。

## 排错顺序

1. 核对当前目录、项目副本、Python 路径和本周前置文件。
2. 对照日志区分定位失败、任务身份不符、权限或内容变化、后置验证失败。
3. 只修当前原因，以新证据运行复验；不能删除校验、关闭急停或手工修改通过状态。

技术参考：[本周官方资料](https://docs.python.org/3/library/venv.html)。

> **迁移样板与依赖**：本目录新增 [case_doc001_migration.py](case_doc001_migration.py)（演示对齐第 6 周 `evidence/migration.json` 成功/失败双路径契约的最小文档域迁移），依赖见 [requirements.txt](requirements.txt)。
