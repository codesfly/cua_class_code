# 第 5 周 02 · 只读受限容器部署 · 配套实操

> 对应第 5 周第 03 节，主线作业见 第 5 周综合作业。核心边界：运行环境可按配方重建，持久状态只落在专用挂载目录，容器运行权限收紧到任务所需的最小范围。

## 前置与运行位置

已完成第 3–4 周工作流与 SQLite 审批状态练习；宿主机 Docker 引擎可用，当前为非 `root` 普通用户（`id -u` 不为 `0`）。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 在独立学员仓库 `$HOME/cua-camp` 中操作，宿主机 Python 命令统一使用 `.venv/bin/python`。

## 本节主文件

[实战案例/05-IP工作助手/Dockerfile](../../../实战案例/05-IP工作助手/Dockerfile) 与 [project.py](../../../实战案例/05-IP工作助手/project.py)。所有修改均在学员仓库 `lessons/ip_assistant/` 副本中进行，不直接修改课程原目录。

## 运行

> **构建前提示**：母本 `Dockerfile` 同时复制 `project.py` 与 `runtime_contract.py`，而初始 `.dockerignore` 白名单仅放行了 `!Dockerfile` 与 `!project.py`。执行构建前，请先在学员副本 `lessons/ip_assistant/.dockerignore` 末尾追加 `!runtime_contract.py`。

```bash
grep -qxF '!runtime_contract.py' lessons/ip_assistant/.dockerignore || printf '!runtime_contract.py\n' >> lessons/ip_assistant/.dockerignore
docker build -t cua-ip-data:local lessons/ip_assistant
```

预期：构建退出 `0`，随后挂载专用目录 `outputs/deploy-lab:/data`，加上 `--rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges --memory 256m --cpus 1 --user "$(id -u):$(id -g)"` 七组安全运行参数，用三个一次性容器依次验证初始化、注入故障退出 `1` 与跨容器无损续跑退出 `0`。

## 自主修改与验收

为 `lessons/ip_assistant/project.py` 的 `workflow` 增加 `--max-seconds` 与 `--simulate-delay` 超时护栏，验证超时在写盘前中止并记录 `timeout` 事件，放宽预算后续跑补齐剩余步骤；严禁把宿主机 `$HOME` 或系统根目录挂载进容器。

**必做提交**：统一按 第 5 周综合作业 执行：若个人题面抽到 `timeout`，按题面秒数实测并在 `evidence/week5.md` 写出预测停止步骤，导出 `evidence/patches/week5.diff` 后还原 `lessons/ip_assistant/` 干净基线，配合已提交的 `outputs/v-run` 运行 `grade.py --repo . --week 5` 自查（详见 [判分说明](../../grading/README.md)）。

## 排错顺序

1. 核对 Docker 引擎已启动、当前账号非 `root`、`.dockerignore` 已放行 `!runtime_contract.py`。
2. 确认挂载源目录 `outputs/deploy-lab` 已提前创建且当前用户具备写权限。
3. 核对镜像名前后的参数顺序（Docker 容器参数在镜像名前，`--workdir /data/run ...` 在镜像名后）。

技术参考：[Docker Run 官方参考文档](https://docs.docker.com/engine/containers/run/)。

> **扩展文件说明**：本目录附带的 `docker-compose.prod.yml`、`ops.sh`、`crontab`、`cua-sandbox.wsb` 为图形桌面容器与 Windows 沙箱的受限部署参考模板，统一采用只读根文件系统（`read_only: true`）、权限裁剪（`cap_drop: [ALL]` + `no-new-privileges`）、非 `root`（`1000:1000`）独立虚拟环境 `/config/cua-venv`、`healthcheck` 及 `flock + timeout` 调用 `/cua-camp/assistant/project.py --workdir /config/briefings/daily-run workflow`（不传 `--yes`）。依赖说明见 [requirements.txt](requirements.txt)。
