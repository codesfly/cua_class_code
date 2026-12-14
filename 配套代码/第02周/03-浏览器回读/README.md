# 第 02 周 · 03-浏览器回读 · 配套实操

> 对应第 2 周第 04 节，必做要求见 第 2 周综合作业。核心思路：先用明确的语义定位与保存后回读把网页任务跑通，再区分哪些分支判断交给模型。

## 前置与运行位置

已将贯穿项目复制到 `lessons/ip_assistant/`，在宿主机 `.venv` 安装好依赖与 Chromium，并已初始化 `outputs/ip-run`。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 完成首次复制、依赖安装与初始化。重开终端先切回 `$HOME/cua-camp` 学员仓库；本节浏览器命令全程在宿主机使用 `.venv/bin/python` 执行。

## 本节主文件

[贯穿项目/browser.py](../../../实战案例/05-IP工作助手/browser.py) 与 [web_fixed.py](../../../实战案例/05-IP工作助手/web_fixed.py)。源码在学员仓库 `lessons/ip_assistant/` 副本中编辑，导出补丁后恢复基线，不直接修改课程资料原文件。同目录保留 `w6_playwright_manual.py` 与 `w6_browseruse_ai.py` 供扩展对照，必做任务以本页与贯穿项目为准。

## 运行

```bash
.venv/bin/python lessons/ip_assistant/web_fixed.py --workdir outputs/ip-run
```

预期：正常路径返回 `verified`（`via="element"`）；`--scenario duplicate`、`disabled` 或 `false-success` 主动停止并退出 `1`；打开 `trace.zip` 可区分失败发生在找控件阶段还是点击保存后的回读校验。

预期失败的命令退出 `1` 后仍要核对 `web-result.json` 与 `trace.zip`；不要把后一条成功命令的退出码记到前一条。每次运行完立即复制到各自独立的 `private/w06-*` 归档目录，防止被下一次运行覆盖。

## 自主修改与验收

在本地 `lessons/ip_assistant/browser.py` 副本中把可访问名称 `Draft` 改成新标签（课堂演示用 `Review draft`，个人作业用个人题面的 `w2.rename_label`），同步修改语义定位器名称，确认 `via` 保持 `"element"` 后导出 `evidence/patches/week2.diff`，并执行 `git checkout lessons/ip_assistant/browser.py` 恢复基线。

提交：读取/填表/回读、`trace.zip` 排错结论、名称变化前后结果与补丁。本周必做统一见 第 2 周综合作业（暂存并提交 `lessons/ip_assistant/`、`outputs/v-run/item.json`、`outputs/v-run/run.json`、`evidence/patches/week2.diff`、`content/week2-cards.csv`、4 小节 `evidence/week2.md` 含 AI 使用台账，并用 `grade.py --repo . --week 2` 本地自查）。课堂模拟、真实本地界面、HTTP 协议夹具和云模型分别注明，缺少的验证照实列出。

## 排错顺序

1. 核对当前目录、项目副本、宿主机 `.venv/bin/python` 与 Chromium 内核是否就绪。
2. 对照 `web-result.json`（特别是 `via` 与 `error_type`）及 `trace.zip` 区分找控件拦停、静默退回截图模板或后置回读失败。
3. 只修当前原因，导出补丁后还原 `Draft` 基线；不能删除 `exact=True`、唯一性或禁用校验。

技术参考：[Playwright Python Locators 文档](https://playwright.dev/python/docs/locators)。
