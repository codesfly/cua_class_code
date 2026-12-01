# W12 · 元素与视觉混合定位 · 配套实操

> 对应 6 周课第 5 周（02–04 节，阶段验收），主线作业见 第 5 周综合作业。能力主线：只有一条定位路径失效，才考虑有边界的回退；歧义和禁用不能靠换路掩盖。

## 前置与运行位置

完成 W10 循环和 W5 元素定位；Pillow、真实浏览器可用。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 首次复制项目、安装依赖并初始化。重开终端先回 W1 学员仓库；宿主用 `.venv/bin/python`，桌面命令只在容器执行。

## 本周主文件

[贯穿项目/browser.py](../../../实战案例/05-IP工作助手/browser.py)。本周源码在学员 `lessons/ip_assistant/` 副本中编辑，不直接改课程原文件。旧扩展参考脚本保留在同目录供对照，当前必做以本页为准。

## 运行



```bash
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent --scenario visual
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent --scenario visual-duplicate
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent --scenario disabled
```

预期：visual 成功并留下真实 screenshot；双标记与禁用退出 1；日志能区分走元素还是截图。

期望失败的命令退出 1 后仍要检查输出文件或数据库；不要把后一条成功命令的退出码记到前一条。重跑产物用新的证据名，初始化用新的运行目录；审批 hash 从本次 waiting 输出取得，不填旧值。

## 自主修改与验收

修改模板标记颜色，先看到旧定位器失败，再同步修改视觉匹配条件；不跳过后置验证。

提交：元素/截图两条路径、重名/禁用阻断、坐标变化与回读。**6 周课必做**统一见 第 5 周综合作业（按个人题面提交 `evidence/patches/week5.diff`、4 小节 `evidence/week5.md` 含 AI 使用台账，并以 `grade.py --repo . --week 5` 自查）。课堂模拟、真实本地界面、HTTP 协议夹具和云模型分别注明，缺少的验证照实列出。

## 排错顺序

1. 核对当前目录、项目副本、Python 路径和本周前置文件。
2. 对照日志区分定位失败、任务身份不符、权限或内容变化、后置验证失败。
3. 只修当前原因，以新证据运行复验；不能删除校验、关闭急停或手工修改通过状态。

技术参考：[本周官方资料](https://playwright.dev/python/docs/screenshots)。
