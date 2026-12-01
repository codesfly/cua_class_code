# W14 · Agent 稳定性与故障恢复 · 配套实操

> 对应 6 周课第 5 周（08–10 节），主线作业见 第 5 周综合作业。能力主线：先判断失败类型，再选择重试、回退、澄清或停止。

## 前置与运行位置

完成 W10–W13，保留每次尝试的独立证据。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 首次复制项目、安装依赖并初始化。重开终端先回 W1 学员仓库；宿主用 `.venv/bin/python`，桌面命令只在容器执行。

## 本周主文件

[贯穿项目/project.py](../../../实战案例/05-IP工作助手/project.py)。本周源码在学员 `lessons/ip_assistant/` 副本中编辑，不直接改课程原文件。旧扩展参考脚本保留在同目录供对照，当前必做以本页为准。

## 运行



```bash
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent --scenario false-success
.venv/bin/python lessons/ip_assistant/network_lab.py --case retry
.venv/bin/python lessons/ip_assistant/verify_project.py ProjectAcceptance.test_resume_and_artifact_integrity ProjectAcceptance.test_bound_approval_reject_duplicate_and_stale
```

预期：假保存被后置检查发现；临时失败恢复；被篡改产物停止；重复审批不增加收据。

期望失败的命令退出 1 后仍要检查输出文件或数据库；不要把后一条成功命令的退出码记到前一条。重跑产物用新的证据名，初始化用新的运行目录；审批 hash 从本次 waiting 输出取得，不填旧值。

## 自主修改与验收

增加一种“保存内容被截短”的故障，保持相同通过标准，证明原验证能发现或修复后能发现。

提交：故障分类、修复前后对照、停止/重试理由与幂等证据。**6 周课必做**统一见 第 5 周综合作业（按个人题面提交 `evidence/patches/week5.diff`、4 小节 `evidence/week5.md` 含 AI 使用台账，并以 `grade.py --repo . --week 5` 自查）。课堂模拟、真实本地界面、HTTP 协议夹具和云模型分别注明，缺少的验证照实列出。

## 排错顺序

1. 核对当前目录、项目副本、Python 路径和本周前置文件。
2. 对照日志区分定位失败、任务身份不符、权限或内容变化、后置验证失败。
3. 只修当前原因，以新证据运行复验；不能删除校验、关闭急停或手工修改通过状态。

技术参考：[本周官方资料](https://docs.python.org/3/library/sqlite3.html)。
