# W7 · 会话、接口与访问异常 · 配套实操

> 对应 6 周课第 3 周（02–04 节），主线作业见 第 3 周综合作业。能力主线：区分正常空数据、失去权限和临时失败，再决定是否重试。

## 前置与运行位置

完成 W6，宿主只需标准库；不需真实平台登录。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 首次复制项目、安装依赖并初始化。重开终端先回 W1 学员仓库；宿主用 `.venv/bin/python`，桌面命令只在容器执行。

## 本周主文件

[贯穿项目/network_lab.py](../../../实战案例/05-IP工作助手/network_lab.py)。本周源码在学员 `lessons/ip_assistant/` 副本中编辑，不直接改课程原文件。反检测原理与工具（`w7_detect_check.py`、`w7_curlcffi_fetch.py`、`w7_camoufox_browser.py`）作为**选修**保留，讲义见 选修 · 平台风控与反检测；旧入口见 历史 README。当前必做以本页为准。

## 运行



```bash
.venv/bin/python lessons/ip_assistant/network_lab.py --case normal
.venv/bin/python lessons/ip_assistant/network_lab.py --case empty
.venv/bin/python lessons/ip_assistant/network_lab.py --case retry
.venv/bin/python lessons/ip_assistant/network_lab.py --case expired
.venv/bin/python lessons/ip_assistant/network_lab.py --case denied
.venv/bin/python lessons/ip_assistant/network_lab.py --case malformed
```

预期：正常一条，空数据零条且成功；临时限流第二次成功；过期/拒绝/坏 JSON 退出 1。

期望失败的命令退出 1 后仍要检查输出文件或数据库；不要把后一条成功命令的退出码记到前一条。重跑产物用新的证据名，初始化用新的运行目录；审批 hash 从本次 waiting 输出取得，不填旧值。

## 自主修改与验收

把最大尝试次数从 2 改为 1，记录 retry 场景由成功转为停止；说明为什么不能用同样办法重试权限拒绝。

提交：六场景结果、尝试次数、规则修改与会话保护说明。**6 周课必做**统一见 第 3 周综合作业（整理 4 小节 `evidence/week3.md` 含 AI 使用台账，并以 `grade.py --repo . --week 3` 自查）。课堂模拟、真实本地界面、HTTP 协议夹具和云模型分别注明，缺少的验证照实列出。

## 排错顺序

1. 核对当前目录、项目副本、Python 路径和本周前置文件。
2. 对照日志区分定位失败、任务身份不符、权限或内容变化、后置验证失败。
3. 只修当前原因，以新证据运行复验；不能删除校验、关闭急停或手工修改通过状态。

技术参考：[本周官方资料](https://docs.python.org/3/library/urllib.request.html)。
