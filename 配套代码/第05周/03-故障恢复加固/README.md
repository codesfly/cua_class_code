# 第 5 周 03 · Agent 失败分类与故障恢复 · 配套实操

> 对应第 5 周第 04 节，主线作业见 第 5 周综合作业。核心边界：先按故障层级分清可重试临时错误与不可重试终态错误，再决定有限重试、停手或交人工处理，并用全文回读拦截假成功与截短保存。

## 前置与运行位置

已完成第 4 周最小 Agent 循环及本周前两节混合定位与受限容器实操；每次实验保留独立退出码与结果归档。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 在独立学员仓库 `$HOME/cua-camp` 中操作，统一使用宿主机 `.venv/bin/python` 执行。

## 本节主文件

- 贯穿项目主文件：[实战案例/05-IP工作助手/project.py](../../../实战案例/05-IP工作助手/project.py)、[browser.py](../../../实战案例/05-IP工作助手/browser.py)、[runtime_contract.py](../../../实战案例/05-IP工作助手/runtime_contract.py) 与 [network_lab.py](../../../实战案例/05-IP工作助手/network_lab.py)。在学员仓库 `lessons/ip_assistant/` 副本中编辑测试。
- 同目录独立离线演示脚本：`w14_robust_agent.py`（纯标准库演示动作后状态校验、故障分类诊断、带随机抖动指数退避重试与可选延迟边界，可通过 `python w14_robust_agent.py --demo` 与 `pytest` 运行）。

## 运行

```bash
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent --scenario false-success
.venv/bin/python lessons/ip_assistant/network_lab.py --case retry
.venv/bin/python lessons/ip_assistant/network_lab.py --case denied
.venv/bin/python lessons/ip_assistant/verify_project.py ProjectAcceptance.test_resume_and_artifact_integrity ProjectAcceptance.test_bound_approval_reject_duplicate_and_stale
```

预期：`false-success` 假保存被 `verify_saved()` 拦下退出 `1`；`--case retry` 临时 `429` 限流第 2 次重试恢复退出 `0`；`--case denied` `403` 权限拒绝第 1 次即停退出 `1`；产物防篡改与重复/过期审批拦截单测通过。

## 自主修改与验收

在 `lessons/ip_assistant/browser.py` 增加 `truncated-save`（点击保存仅写入前 4 个字）故障场景，**并同步在 `lessons/ip_assistant/project.py` 的 `--scenario choices` 列表注册 `'truncated-save'`**；保持原有 `verify_saved()` 全文比对标准不变，验证 `truncated-save` 退出 `1`（状态为 `failed`）且 `normal` 场景仍退出 `0`。

**必做提交**：统一按 第 5 周综合作业 执行：导出 `git diff lessons/ip_assistant/ > evidence/patches/week5.diff` 后执行 `git checkout lessons/ip_assistant/` 还原干净基线，确认 `verify_project.py` 全量 14 项测试零跳过通过，连同已提交的 `outputs/v-run/item.json`、`outputs/v-run/run.json` 与四小节 `evidence/week5.md` 运行 `grade.py --repo . --week 5` 自查（详见 [判分说明](../../grading/README.md)）。

## 排错顺序

1. 核对当前工作目录、学员副本是否干净（测试完是否已还原基线）及 `outputs/v-run` 文件是否已提交到 Git `HEAD`。
2. 抽到 `truncation` 题面若退出码为 `2`，检查是否漏在 `project.py` `--scenario choices` 中注册 `'truncated-save'` 或补丁漏收 `project.py`。
3. 严禁删改 `verify_saved()`、关闭急停或手改 `agent-result.json` 状态。

技术参考：[Python sqlite3 标准库事务文档](https://docs.python.org/3/library/sqlite3.html)。
