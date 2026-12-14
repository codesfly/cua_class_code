# 第 3 周 03 · 模型工具协议与循环骨架 · 配套实操

> 对应 6 周课第 3 周第 04 节，主线作业见 第 3 周综合作业。能力主线：模型只返回结构化工具调用提议，由本机宿主程序做白名单校验、动手执行并把回读结果传回。

## 前置与运行位置

完成前序跨应用桥接练习；本地模型协议模拟服务不需要配置云端密钥，选做真实云端模型入口时需本人配置环境变量 `CUA_MODEL_KEY`。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 首次复制项目、安装依赖并初始化。重开终端先回到学员仓库 `$HOME/cua-camp`；宿主机用 `.venv/bin/python`，桌面命令只在隔离容器内执行。

## 本节主文件

[贯穿项目/project.py](../../../实战案例/05-IP工作助手/project.py)。源码在学员仓库 `lessons/ip_assistant/` 副本中编辑，不直接修改课程原文件。同目录保留离线循环骨架 `w9_loop_skeleton.py` 供对照，当前必做以本页为准。

## 运行

```bash
.venv/bin/python lessons/ip_assistant/verify_project.py ProjectAcceptance.test_forbidden_and_wrong_target BrowserAcceptance.test_real_http_tool_protocol_with_local_fixture; echo $?
```

预期：两项测试末尾均打印 `... ok`（确认未出现 `skipped`），退出码 `0`；未登记工具、错误选题编号、多余参数均被 `validate_action` 拒绝；本地协议模拟测试收到 `role: "tool"` 回传结果并完成真实无头浏览器回读。注意：本地协议模拟通过不等同于真实云端大模型已验证。

期望被拦截的命令（如 `--scenario forbidden` 或个人未知动作场景）退出 `1` 后，仍要检查 `outputs/ip-run/agent-result.json` 是否记录为 `status: "failed"` 且 `steps: 0`；不要把后一条成功命令的退出码记到前一条。

## 自主修改与验收

按个人题面分配的 `w3.unknown_scenario` 与 `w3.unknown_action`，在 `lessons/ip_assistant/project.py` 中**同步改齐两处**（切勿放宽 `validate_action` 或 `tools_schema` 白名单）：
1. 在 `agent()` 本地回放 `if scenario == "forbidden":` 分支下方，新增 `if scenario == "<w3.unknown_scenario>":` 发出 `<w3.unknown_action>`；
2. **同步把 `<w3.unknown_scenario>` 加进文件末尾 `agent` 子命令 `--scenario` 的 `choices` 列表**（若漏加 `choices`，命令行参数解析会直接退出 `2`，无法进入 `validate_action` 触发退出 `1`）。

实测拦截生效后，执行 `git diff lessons/ip_assistant/project.py > evidence/patches/week3.diff` 导出补丁，**随即务必执行 `git checkout -- lessons/ip_assistant/project.py` 将 `project.py` 还原回干净基线**（不要直接提交改过的 `project.py`），并说明遇到未知动作时应在哪一层修复。

提交：工具菜单输出、参数拒绝记录、本地协议回传记录、`evidence/patches/week3.diff` 与验证范围声明。**6 周课必做**统一见 第 3 周综合作业（汇总 4 小节 `evidence/week3.md` 含 AI 使用台账，并以 `grade.py --repo . --week 3` 自查）。本地回放、本地 HTTP 协议模拟服务和真实云模型（基线模型 `deepseek-flash`）须分别注明，未实测项如实列出。

## 排错顺序

1. 核对当前目录、`.venv/bin/python` 与 Playwright Chromium 是否已安装就绪。
2. 核对 `evidence/patches/week3.diff` 是否同时包含回放分支和 `--scenario choices` 两处改动，且未触碰白名单函数。
3. 导出补丁后确认 `git status --short lessons/ip_assistant/project.py` 为空（基线已还原），再跑 `grade.py --repo . --week 3` 复验。

技术参考：[DeepSeek 工具调用官方文档](https://api-docs.deepseek.com/guides/tool_calls/)。
