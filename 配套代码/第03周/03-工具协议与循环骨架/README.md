# W9 · 模型调用与 Computer Use 原理 · 配套实操

> 对应 6 周课第 3 周（08–10 节），主线作业见 第 3 周综合作业。能力主线：模型返回工具意图，由宿主校验、执行并把结果交回。

## 前置与运行位置

完成 W8；本地模型协议夹具不需要 Key，真实模型入口需本人授权凭据。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 首次复制项目、安装依赖并初始化。重开终端先回 W1 学员仓库；宿主用 `.venv/bin/python`，桌面命令只在容器执行。

## 本周主文件

[贯穿项目/project.py](../../../实战案例/05-IP工作助手/project.py)。本周源码在学员 `lessons/ip_assistant/` 副本中编辑，不直接改课程原文件。旧扩展参考脚本保留在同目录供对照，当前必做以本页为准。

## 运行



```bash
.venv/bin/python lessons/ip_assistant/verify_project.py ProjectAcceptance.test_forbidden_and_wrong_target BrowserAcceptance.test_real_http_tool_protocol_with_local_fixture
```

预期：未知工具、错误 ID、多余参数被拒；协议测试收到 tool 结果并完成真实浏览器回读。此结果不等同于云模型成功。

期望失败的命令退出 1 后仍要检查输出文件或数据库；不要把后一条成功命令的退出码记到前一条。重跑产物用新的证据名，初始化用新的运行目录；审批 hash 从本次 waiting 输出取得，不填旧值。

## 自主修改与验收

在固定响应副本中加入未知动作，保留拒绝证据；解释在哪一层修复，而不是放宽所有白名单。

提交：工具 schema、参数拒绝、HTTP 回传证据与验证范围。**6 周课必做**统一见 第 3 周综合作业（按个人题面提交 `evidence/patches/week3.diff`、4 小节 `evidence/week3.md` 含 AI 使用台账，并以 `grade.py --repo . --week 3` 自查）。课堂模拟、真实本地界面、HTTP 协议夹具和云模型分别注明，缺少的验证照实列出。

## 排错顺序

1. 核对当前目录、项目副本、Python 路径和本周前置文件。
2. 对照日志区分定位失败、任务身份不符、权限或内容变化、后置验证失败。
3. 只修当前原因，以新证据运行复验；不能删除校验、关闭急停或手工修改通过状态。

技术参考：[本周官方资料](https://api-docs.deepseek.com/guides/tool_calls/)。
