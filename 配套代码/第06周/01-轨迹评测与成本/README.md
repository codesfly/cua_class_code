# 01-轨迹评测与成本 · 配套实操

> 对应 6 周课第 6 周（第 02 节），主线作业见 第 6 周综合作业。能力主线：固定同一批任务集与通过标准，把业务完成率与经核验正确停止率分开汇报，并理清离线零调用与真实模型成本边界。

## 前置与运行位置

完成第 5 周故障恢复测试；使用新的评测输出文件名。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 首次复制项目、安装依赖并初始化。重开终端先切回个人学员仓库（如 `~/cua-camp`）；宿主机统一用 `.venv/bin/python`，原生桌面命令只在隔离桌面容器内执行。

## 本周主文件

[贯穿项目/evaluate.py](../../../实战案例/05-IP工作助手/evaluate.py)。本周源码在学员仓库 `lessons/ip_assistant/` 副本中编辑，导出补丁后还原干净基线，不直接改动课程原文件。同目录保留 `trace.py`、`errors.py`、`eval_set.py`、`cost.py`、[w15_cheatsheet.md](w15_cheatsheet.md) 以及 `samples/real-vision.json`、`samples/real-grounding.json` 脱敏实测样本供对照参考，当前必做以本页与第 6 周综合作业为准。

## 运行

```bash
.venv/bin/python lessons/ip_assistant/evaluate.py --output outputs/evaluation.json
```

预期：`fixed` 与 `replay` 各跑 6 个场景，共 12 个行为检查；预期完成 4 个任务（`4/4`）、8 个按原因正确停止（`8/8`），总行为检查 `12/12`，真实模型调用为 `0`。

期望失败的命令退出 `1` 后仍要检查输出文件或数据库是否零残留；不要把后一条成功命令的退出码记到前一条。重跑产物请使用新的文件名，初始化请使用新的运行目录。

## 自主修改与验收

在保留原有 6 个基准场景只增不删的前提下，新增至少 1 个自定义测试场景，先写修改前预测，再同时跑 `fixed` 与 `replay` 两种策略，按各自分母说明业务完成率、经核验正确停止率与总题数分母的变化。

提交：固定评测集、分母、业务完成率与正确停止率、本地耗时与真实成本边界。**6 周课必做**统一见 第 6 周综合作业（提交 `evidence/patches/week6-eval.diff`、`outputs/v-eval.json`、4 小节 `evidence/week6.md` 含 AI 使用台账，导出补丁时用目录级 `git diff lessons/ip_assistant/` 确保不漏 `browser.py`，还原干净基线后以 `grade.py --repo . --week 6` 自查）。课堂模拟、真实本地界面、HTTP 协议夹具和云模型分别注明，未测项目如实列出。

## 排错顺序

1. 核对当前目录、项目副本、Python 路径和本周前置文件。
2. 对照日志区分定位失败、任务身份不符、权限或内容变化、后置验证失败。
3. 只修当前原因，以新证据运行复验；不能删除校验、关闭急停或手工修改通过状态。

技术参考：[本周官方资料](https://docs.python.org/3/library/time.html)。
