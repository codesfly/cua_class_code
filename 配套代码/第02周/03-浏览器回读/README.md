# W6 · 浏览器自动化与 AI 操作对照 · 配套实操

> 对应 6 周课第 2 周（08–10 节），主线作业见 第 2 周综合作业。能力主线：先用明确的定位与回读把网页任务做通，再讨论哪些决策交给模型。

## 前置与运行位置

已复制项目并在宿主虚拟环境安装依赖和 Chromium；先生成 outputs/ip-run。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 首次复制项目、安装依赖并初始化。重开终端先回 W1 学员仓库；宿主用 `.venv/bin/python`，桌面命令只在容器执行。

## 本周主文件

[贯穿项目/browser.py](../../../实战案例/05-IP工作助手/browser.py)。本周源码在学员 `lessons/ip_assistant/` 副本中编辑，不直接改课程原文件。旧扩展参考脚本保留在同目录供对照，当前必做以本页为准。

## 运行



```bash
.venv/bin/python lessons/ip_assistant/web_fixed.py --workdir outputs/ip-run
```

预期：正常路径 verified；--scenario duplicate 或 disabled 停止；trace.zip 可回看，说明失败发生在定位还是动作后验证。

期望失败的命令退出 1 后仍要检查输出文件或数据库；不要把后一条成功命令的退出码记到前一条。重跑产物用新的证据名，初始化用新的运行目录；审批 hash 从本次 waiting 输出取得，不填旧值。

## 自主修改与验收

在本地页面副本中把可访问名称 Draft 改成 Review draft，再同步修改定位器；保存修改前失败与修改后成功。

提交：读取/填表/回读、trace、名称变化前后结果。**6 周课必做**统一见 第 2 周综合作业（按个人题面提交 `evidence/patches/week2.diff`、4 小节 `evidence/week2.md` 含 AI 使用台账，并以 `grade.py --repo . --week 2` 自查）。课堂模拟、真实本地界面、HTTP 协议夹具和云模型分别注明，缺少的验证照实列出。

## 排错顺序

1. 核对当前目录、项目副本、Python 路径和本周前置文件。
2. 对照日志区分定位失败、任务身份不符、权限或内容变化、后置验证失败。
3. 只修当前原因，以新证据运行复验；不能删除校验、关闭急停或手工修改通过状态。

技术参考：[本周官方资料](https://playwright.dev/python/docs/locators)。
