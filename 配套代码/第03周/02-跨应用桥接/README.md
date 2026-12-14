# 第 3 周 02 · 跨应用桥接与断点续跑 · 配套实操

> 对应 6 周课第 3 周第 03 节（中期阶段验收），主线作业见 第 3 周综合作业。能力主线：跨应用交接必须绑定同一任务身份与运行编号，失败续跑前先校验已完成产物的哈希是否完好。

## 前置与运行位置

第 1 周导出的 `outputs/topic.md` 已初始化进运行目录；第 2 周隔离容器桌面生成的真实回执 `private/lab/w05-native.json` 可读且 `run_id` 与 `outputs/ip-run/run.json` 一致。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 首次复制项目、安装依赖并初始化。重开终端先回到学员仓库 `$HOME/cua-camp`；宿主机用 `.venv/bin/python`，桌面命令只在隔离容器内执行。

## 本节主文件

[贯穿项目/bridge.py](../../../实战案例/05-IP工作助手/bridge.py) 与 `project.py`（`workflow` 子命令）。源码在学员仓库 `lessons/ip_assistant/` 副本中编辑，不直接修改课程原文件。同目录保留扩展对照脚本 `w8_hybrid_desktop_to_web.py` 供参考，当前必做以本页为准。

## 运行

```bash
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run workflow --fail-at draft; echo $?
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run workflow; echo $?
.venv/bin/python lessons/ip_assistant/bridge.py --workdir outputs/ip-run --desktop private/lab/w05-native.json; echo $?
.venv/bin/python lessons/ip_assistant/verify_project.py ProjectAcceptance.test_resume_and_artifact_integrity BrowserAcceptance.test_bridge_receipt_binding_and_failed_result; echo $?
```

预期：第一次在 `draft` 前注入故障退出 `1`，第二次同目录续跑退出 `0` 且 `brief.json` 不重写；桥接只接受同 `run_id` 与同 `topic_id` 的 `verified` 回执，错回执必须退出 `1` 并把 `bridge-result.json` 标记为 `failed`。

注意：期望失败的命令退出 `1` 后，仍要检查运行目录下的状态文件（如 `workflow.json`、`events.jsonl` 与 `bridge-result.json`）；不要把后一条成功命令的退出码记到前一条。换新选题重跑时必须初始化新的运行目录（如 `outputs/ip-run-2`），并回隔离容器重新生成绑定新 `run_id` 的真实桌面回执。

## 自主修改与验收

从第 1 周候选池换第二条选题新建运行目录 `outputs/ip-run-2`，回隔离容器重新生成对应桌面回执并完成桥接；不能只手工修改旧回执中的编号。

提交：按个人题面 `w3.fail_at` 在 `outputs/v-run` 上完成故障注入续跑与真实回执桥接，保留 `events.jsonl`、`brief/draft/package.json` 与 `bridge-result.json`。**6 周课必做**统一见 第 3 周综合作业（配合下一模块 `03-工具协议与循环骨架` 产出的 `evidence/patches/week3.diff`、本周 3 张查证卡及 4 小节 `evidence/week3.md`，以 `grade.py --repo . --week 3` 自查）。本机模拟表单、容器真实桌面、HTTP 协议模拟服务和真实云模型须分别注明验证范围，未实测项如实列出。

## 排错顺序

1. 核对当前目录、项目副本、Python 路径和跨周前置文件（`run_id` 与 `topic_id` 是否一致）。
2. 对照日志区分回执运行编号不符、选题编号不符、产物指纹被篡改或浏览器回读失败。
3. 只修当前原因，用新运行目录或真实回执复验；不能删除哈希校验或手工把 `failed` 改成 `verified`。

技术参考：[Python 官方文档 `hashlib`](https://docs.python.org/3/library/hashlib.html)。
