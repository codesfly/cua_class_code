# W13 · 隔离运行与部署 · 配套实操

> 对应 6 周课第 5 周（05–07 节），主线作业见 第 5 周综合作业。能力主线：环境能够重建，状态能够保留，运行权限与任务需要相匹配。

## 前置与运行位置

完成 W8 工作流与 W11 状态概念；宿主 Docker 可用；专用输出目录具备容器 UID 写权限。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 首次复制项目、安装依赖并初始化。重开终端先回 W1 学员仓库；宿主用 `.venv/bin/python`，桌面命令只在容器执行。

## 本周主文件

[贯穿项目/Dockerfile](../../../实战案例/05-IP工作助手/Dockerfile)。本周源码在学员 `lessons/ip_assistant/` 副本中编辑，不直接改课程原文件。旧扩展参考脚本保留在同目录供对照，当前必做以本页为准。

## 运行



> **构建前提示**：母本 `Dockerfile` 已同步复制 `project.py` 与 `runtime_contract.py`，而母本 `.dockerignore` 保留了教学用最小白名单（仅含 `!Dockerfile` 与 `!project.py`）。执行构建前，请先按教程在学员副本 `lessons/ip_assistant/.dockerignore` 末尾补齐 `!runtime_contract.py`。

```bash
docker build -t cua-ip-data:local lessons/ip_assistant
```

预期：构建后按本周部署步骤在全新受限容器初始化、失败、续跑；保留版本与运行限制说明。

期望失败的命令退出 1 后仍要检查输出文件或数据库；不要把后一条成功命令的退出码记到前一条。重跑产物用新的证据名，初始化用新的运行目录；审批 hash 从本次 waiting 输出取得，不填旧值。

## 自主修改与验收

为自己的项目加一个明确的最大运行时长，在测试进程中验证超时会停止；不得把所有系统目录挂载到容器。

提交：镜像构建、受限运行、跨容器续跑与数据保留。**6 周课必做**统一见 第 5 周综合作业（按个人题面提交 `evidence/patches/week5.diff`、4 小节 `evidence/week5.md` 含 AI 使用台账，并以 `grade.py --repo . --week 5` 自查）。课堂模拟、真实本地界面、HTTP 协议夹具和云模型分别注明，缺少的验证照实列出。

## 排错顺序

1. 核对当前目录、项目副本、Python 路径和本周前置文件。
2. 对照日志区分定位失败、任务身份不符、权限或内容变化、后置验证失败。
3. 只修当前原因，以新证据运行复验；不能删除校验、关闭急停或手工修改通过状态。

技术参考：[本周官方资料](https://docs.docker.com/engine/containers/run/)。

完整受限启动、故障与续跑命令见 部署教程。

> **扩展文件说明**：本目录附带的 `docker-compose.prod.yml`、`ops.sh`、`crontab`、`cua-sandbox.wsb` 为桌面/Windows 扩展运行参考模板，已统一收紧为只读根文件系统（`read_only: true`）、降权（`cap_drop: [ALL]` + `no-new-privileges`）、非 root `.venv`、`healthcheck`、`flock + timeout` 与只读映射；使用前须按自身环境固定镜像摘要与输入目录。依赖说明见 [requirements.txt](requirements.txt)。
