# 第 5 周 01 · 元素与视觉混合定位 · 配套实操

> 对应第 5 周第 02 节（混合定位阶段验收），主线作业见 第 5 周综合作业。核心边界：优先走语义元素定位，只在唯一目标缺失语义标签（`count == 0`）时有限回退视觉定位；重名歧义与禁用状态必须当场停手，不能换走视觉路线绕过。

## 前置与运行位置

已完成第 2 周浏览器定位与第 4 周最小 Agent 循环；宿主机 `.venv` 中 `Pillow`、`playwright` 与无头 Chromium 可用。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 在第 1 周建立的独立学员仓库 `$HOME/cua-camp` 中操作，宿主机命令统一使用 `.venv/bin/python` 执行。

## 本节主文件

- 贯穿项目主文件：[实战案例/05-IP工作助手/browser.py](../../../实战案例/05-IP工作助手/browser.py) 与 [grounding.py](../../../实战案例/05-IP工作助手/grounding.py)。请在学员仓库 `lessons/ip_assistant/` 副本中编辑测试，不直接修改课程原目录。
- 同目录独立离线演示脚本：`w12_hybrid_locate.py`（默认蓝色锚点 `DEFAULT_ANCHOR_RGB = (31, 113, 222)` 与 `browser.py` 一致，可通过 `python w12_hybrid_locate.py --demo` 及 `pytest` 验证元素优先、像素连通域回退与双锚点歧义拦截）。

## 运行

```bash
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent --scenario visual
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent --scenario visual-duplicate
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent --scenario disabled
```

预期：`visual` 成功退出 `0` 并留下真实 `locate.png` 截图与回读校验；`visual-duplicate` 与 `disabled` 退出 `1`（其中 `disabled` 在元素层停手，不生成 `locate.png`）。

每跑完一条命令先检查 `echo $?` 与输出文件，不要把后一条成功命令的退出码误记到前一条失败命令上。

## 自主修改与验收

修改 `lessons/ip_assistant/browser.py` 页面锚点颜色，先确认旧匹配条件报 `missing_visual_anchor` 退出 `1`，再同步修改顶部 `ANCHOR_RGB` 恢复通过，且不删改 `#draft` 回读与 `verify_saved` 后置核对。

**必做提交**：统一按 第 5 周综合作业 执行：确认个人题面目录 `outputs/v-run/item.json` 与 `outputs/v-run/run.json` 已提交在仓库中，按个人题面导出 `evidence/patches/week5.diff` 后还原 `lessons/ip_assistant/` 干净基线，撰写四小节一页纸 `evidence/week5.md`（含 AI 使用台账），并以 `grade.py --repo . --week 5` 本地自查（详见 [判分说明](../../grading/README.md)）。本地模板模拟与真实云端视觉模型须分别如实注明。

## 排错顺序

1. 核对当前工作目录、学员副本路径、`.venv/bin/python` 解释器及 `outputs/ip-run` / `outputs/v-run` 前置文件。
2. 对照报错区分定位歧义/缺失、任务 `topic_id` 不符、控件禁用或后置回读失败。
3. 每次只修当前根因并以新目录或清理后的诊断目录复验，禁止删减回读校验。

技术参考：[Playwright Python Screenshots 官方文档](https://playwright.dev/python/docs/screenshots)。
