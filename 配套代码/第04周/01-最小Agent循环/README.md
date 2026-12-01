# W10 · 亲手实现最小 Agent · 配套实操

> 对应 6 周课第 4 周（03–06 节，阶段验收），主线作业见 第 4 周综合作业。能力主线：循环必须根据动作后的新观察决定继续、结束或停止。

## 前置与运行位置

完成 W9 协议与 W6 页面读写；outputs/ip-run 存在。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 首次复制项目、安装依赖并初始化。重开终端先回 W1 学员仓库；宿主用 `.venv/bin/python`，桌面命令只在容器执行。

## 本周主文件

[贯穿项目/project.py](../../../实战案例/05-IP工作助手/project.py)。本周源码在学员 `lessons/ip_assistant/` 副本中编辑，不直接改课程原文件。旧扩展参考脚本保留在同目录供对照，当前必做以本页为准。

## 运行



```bash
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent --max-steps 1
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent --scenario forbidden
```

预期：正常三步 verified；只给一步时停止，禁止工具停止；agent-result.json 不得残留上次成功状态。

期望失败的命令退出 1 后仍要检查输出文件或数据库；不要把后一条成功命令的退出码记到前一条。重跑产物用新的证据名，初始化用新的运行目录；审批 hash 从本次 waiting 输出取得，不填旧值。

## 自主修改与验收

按教程六步清单亲手重建循环，验证正常、步数上限和假成功；再接真实模型，单列模型、日期与 usage。

提交：六组件定位、循环轨迹、停止与当前结果文件。**6 周课必做**统一见 第 4 周综合作业（自写 `lessons/ip_assistant/my_agent.py` 并输出 `my-agent-result.json`，提交 4 小节 `evidence/week4.md` 含 AI 使用台账，并以 `grade.py --repo . --week 4` 自查）。课堂模拟、真实本地界面、HTTP 协议夹具和云模型分别注明，缺少的验证照实列出。

## 排错顺序

1. 核对当前目录、项目副本、Python 路径和本周前置文件。
2. 对照日志区分定位失败、任务身份不符、权限或内容变化、后置验证失败。
3. 只修当前原因，以新证据运行复验；不能删除校验、关闭急停或手工修改通过状态。

技术参考：[本周官方资料](https://api-docs.deepseek.com/guides/tool_calls/)。
