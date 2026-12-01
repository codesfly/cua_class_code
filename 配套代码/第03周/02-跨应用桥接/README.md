# W8 · 跨应用工作流与中期交付 · 配套实操

> 对应 6 周课第 3 周（05–07 节，中期阶段验收），主线作业见 第 3 周综合作业。能力主线：交接必须绑定同一个任务身份，失败续跑还要检查旧产物是否仍可信。

## 前置与运行位置

W3 topic.md 已导入项目；W5 真实桌面回执 private/lab/w05-native.json 可读。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 首次复制项目、安装依赖并初始化。重开终端先回 W1 学员仓库；宿主用 `.venv/bin/python`，桌面命令只在容器执行。

## 本周主文件

[贯穿项目/bridge.py](../../../实战案例/05-IP工作助手/bridge.py)。本周源码在学员 `lessons/ip_assistant/` 副本中编辑，不直接改课程原文件。旧扩展参考脚本保留在同目录供对照，当前必做以本页为准。

## 运行



```bash
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run workflow --fail-at draft
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run workflow
.venv/bin/python lessons/ip_assistant/bridge.py --workdir outputs/ip-run --desktop private/lab/w05-native.json
```

预期：第一次期望失败，第二次完成且 brief 不重写；桥接只接受同 ID verified 回执；错 ID 必须停止。

期望失败的命令退出 1 后仍要检查输出文件或数据库；不要把后一条成功命令的退出码记到前一条。重跑产物用新的证据名，初始化用新的运行目录；审批 hash 从本次 waiting 输出取得，不填旧值。

## 自主修改与验收

换一个 W3 选题新建运行目录，重新生成对应桌面回执并桥接；不能只改回执中的 ID。

提交：跨应用结果、故障续跑、产物完整性、换输入演示。**6 周课必做**统一见 第 3 周综合作业（按个人题面提交 `outputs/v-run` 产物、`evidence/patches/week3.diff`、4 小节 `evidence/week3.md` 含 AI 使用台账，并以 `grade.py --repo . --week 3` 自查）。课堂模拟、真实本地界面、HTTP 协议夹具和云模型分别注明，缺少的验证照实列出。

## 排错顺序

1. 核对当前目录、项目副本、Python 路径和本周前置文件。
2. 对照日志区分定位失败、任务身份不符、权限或内容变化、后置验证失败。
3. 只修当前原因，以新证据运行复验；不能删除校验、关闭急停或手工修改通过状态。

技术参考：[本周官方资料](https://docs.python.org/3/library/hashlib.html)。
