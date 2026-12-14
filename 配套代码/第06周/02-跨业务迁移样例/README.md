# 02-跨业务迁移样例 · 配套实操

> 对应 6 周课第 6 周（第 01、03、04 节，跨业务迁移与结营验收），主线作业见 第 6 周综合作业。能力主线：让别人在干净目录里能够独立复现，并证明通用程序模块能切换到新的非自媒体业务任务。

## 前置与运行位置

完成前五周必做验收，使用全新干净克隆目录复现验证；保留原 IP 项目基线作为对照。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 首次复制项目、安装依赖并初始化。重开终端先切回个人学员仓库（如 `~/cua-camp`）；宿主机统一用 `.venv/bin/python`，原生桌面命令只在隔离桌面容器内执行。

## 本周主文件

[贯穿项目/README.md](../../../实战案例/05-IP工作助手/README.md)。本周默认 `DOC001` 起点与 14 项基准测试针对干净基线 `lessons/ip_assistant/` 运行；个人非自媒体规则在独立副本 `lessons/ip_assistant_migration/` 中编辑，不直接改动基线或课程原文件。同目录提供口播知识库四步迁移示例 [knowledge_lib_demo.py](knowledge_lib_demo.py)、跨行业双路径迁移样板 [case_doc001_migration.py](case_doc001_migration.py)、信息澄清样板 [ambiguity.py](ambiguity.py) 与三类扩展案例（`case_docs.py`、`case_content.py`、`case_messages.py`），当前必做以本页与第 6 周综合作业为准。

## 运行

```bash
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/document-run init --domain documents
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/document-run workflow
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/document-run agent
.venv/bin/python lessons/ip_assistant/verify_project.py
```

预期：`DOC001` 走通同一浏览器执行与回读验证流程；另在独立副本提交个人改动的非自媒体业务规则。全套测试结果必须注明依赖版本、操作系统与模拟/真实范围。

期望失败的命令退出 `1` 后仍要检查输出文件或数据库是否零残留；不要把后一条成功命令的退出码记到前一条。重跑产物请使用新的文件名，初始化请使用新的运行目录；审批 `hash` 从当次 `waiting` 输出获取，不填旧值。

## 自主修改与验收

将自己的一个非自媒体业务任务接进独立副本 `lessons/ip_assistant_migration/`，明确至少一个新增字段或准入阻断规则，实际跑通成功（退出 `0` 带新字段）与失败（退出 `1` 无残留文件）两条路径。

提交：干净复现记录、结营路演准备、迁移双路径记录、故障证据与待验证清单。**6 周课必做**统一见 第 6 周综合作业（提交干净复现证据、`evidence/migration.json`、`outputs/w16-real-model/agent-result.json` 与 4 小节 `evidence/week6.md` 含 AI 使用台账，并以 `grade.py --repo . --week 6` 自查）。课堂模拟、真实本地界面、HTTP 协议夹具和云模型分别注明，未测项目如实列出。

## 排错顺序

1. 核对当前目录、项目副本、Python 路径和本周前置文件。
2. 对照日志区分定位失败、任务身份不符、权限或内容变化、后置验证失败。
3. 只修当前原因，以新证据运行复验；不能删除校验、关闭急停或手工修改通过状态。

技术参考：[本周官方资料](https://docs.python.org/3/library/venv.html)。

> **迁移样板、口播知识库示例、四大行业模拟样本与依赖**：
> - [knowledge_lib_demo.py](knowledge_lib_demo.py)：对应第 01 节选做演示，展示采集校验、SHA-256 原件封存、SQLite 防重入库与带时间戳溯源查询如何跨 `T-P001` / `DOC001` / `MTG-01` 复用。
> - [case_doc001_migration.py](case_doc001_migration.py)：对齐第 6 周 `evidence/migration.json` 成功/失败双路径零残留要求，内置默认 `doc001` 与 **4 套跨行业实战模板（4 选 1）**：
>   1. `ecommerce`（电商多平台上架合规巡检与草稿核验，新增字段 `cma_report_no` / `sale_price` / `floor_price`）
>   2. `erp_quote`（外贸/制造老桌面 ERP 询盘核价交接，新增字段 `erp_receipt_id` / `gross_margin_pct`）
>   3. `bidding`（招投标资质与公开标准多源取证，新增字段 `standard_code` / `standard_status` / `cert_valid_until`）
>   4. `store_ticket`（连锁门店多后台客诉工单巡检与分级拦截，新增字段 `platform_source` / `risk_level`）
> - `samples/`：配齐上述四大行业的合规放行样本（`*_ok.md`）与触发红线拦截样本（`*_bad.md`），可直接拷入 `lessons/ip_assistant_migration/samples/` 改造个人阈值或新增字段；依赖见 [requirements.txt](requirements.txt)。
