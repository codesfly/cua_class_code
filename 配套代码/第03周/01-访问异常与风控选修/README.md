# 第 3 周 01 · 会话、接口与访问异常 · 配套实操

> 对应 6 周课第 3 周第 02 节，主线作业见 第 3 周综合作业。能力主线：区分正常空数据、失去权限和临时失败，再决定是否重试。

## 前置与运行位置

完成第 2 周浏览器定位与回读练习，宿主机只需 Python 标准库；无需登录真实平台。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 首次复制项目、安装依赖并初始化。重开终端先回到学员仓库 `$HOME/cua-camp`；宿主机用 `.venv/bin/python`，桌面命令只在隔离容器内执行。

## 本节主文件

[贯穿项目/network_lab.py](../../../实战案例/05-IP工作助手/network_lab.py)。源码在学员仓库 `lessons/ip_assistant/` 副本中编辑，不直接修改课程原文件。反检测原理与工具（`w7_detect_check.py`、`w7_curlcffi_fetch.py`、`w7_camoufox_browser.py`）作为**选修**保留在同目录，讲义见 选修 · 平台风控与反检测，当前必做以本页为准。

## 运行

```bash
.venv/bin/python lessons/ip_assistant/network_lab.py --case normal; echo $?
.venv/bin/python lessons/ip_assistant/network_lab.py --case empty; echo $?
.venv/bin/python lessons/ip_assistant/network_lab.py --case retry; echo $?
.venv/bin/python lessons/ip_assistant/network_lab.py --case expired; echo $?
.venv/bin/python lessons/ip_assistant/network_lab.py --case denied; echo $?
.venv/bin/python lessons/ip_assistant/network_lab.py --case malformed; echo $?
```

预期：`normal` 返回 1 条记录且退出 `0`；`empty` 返回空列表 `[]` 且退出 `0`（不重试）；`retry` 临时限流第 2 次恢复且退出 `0`；`expired` / `denied` / `malformed` 退出 `1`。

注意：期望失败的命令（`expired` / `denied` / `malformed`）退出 `1` 时仅在标准错误流输出 `[停]` 提示，不生成 JSON 文件；每条命令后紧跟 `; echo $?` 核对退出码，不要把后一条成功命令的退出码记到前一条，也不要给失败行手工补写 `attempts` 字段。

## 自主修改与验收

把 `fetch()` 最大尝试次数 `attempts` 从 `2` 改为 `1`，记录 `retry` 场景由恢复成功转为报错停止（退出 `1`），验证完后改回 `attempts=2`；说明为什么不能靠增加重试次数去处理 `401/403` 权限拒绝。

提交：将六场景结果、重试次数对照修改与会话隔离保护说明汇总进本周必交的一页纸 `evidence/week3.md`。**6 周课必做**统一见 第 3 周综合作业（整理 4 小节 `evidence/week3.md` 含 AI 使用台账，并以 `grade.py --repo . --week 3` 自查）。本机模拟接口服务、本地界面、HTTP 协议模拟服务和真实云模型须分别注明验证范围，未实测项如实列出。

## 排错顺序

1. 核对当前目录、项目副本、Python 路径和前置文件。
2. 对照终端输出区分会话失效、权限拒绝、临时限流和响应格式损坏。
3. 只修当前原因，以新运行结果复验；不能吞掉异常返回空列表或手工伪造通过状态。

技术参考：[Python 官方文档 `urllib.request`](https://docs.python.org/3/library/urllib.request.html)。
