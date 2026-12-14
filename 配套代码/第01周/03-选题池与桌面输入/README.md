# 03 · 选题池防重、口播稿检查与 TTS 读音转写

> 对应 6 周课第 1 周（05–06 节）。沿用 [02 作品数据筛选](../02-作品数据筛选/README.md) 的 `outputs/selected.json`，在 `01` 建立的学员仓库运行。

## 1. 从作品到选题池（幂等防重与独占导出）

```bash
cd "$HOME/cua-camp"
.venv/bin/python lessons/W03/topics.py prepare outputs/selected.json outputs/inbox.csv --observed-on 2026-11-07
cp lessons/W03/candidates.csv outputs/candidates.csv
.venv/bin/python lessons/W03/topics.py add outputs/candidates.csv outputs/inbox.csv
.venv/bin/python lessons/W03/topics.py add outputs/candidates.csv outputs/inbox.csv
.venv/bin/python lessons/W03/topics.py pick outputs/candidates.csv T-P001 outputs/topic.md
```

`cp` 只在第一次建空池时执行；已有候选池时不要再复制空表覆盖。日期是课堂模拟观察日期，换自己的材料时填实际日期。

预期：转换 2 条；第一次新增 2、跳过 0；第二次新增 0、跳过 2；导出 T-P001。打开 `outputs/topic.md`，应含“酱油国标怎么看”、选题 ID T-P001、来源 `course_sample · course:P001`。T-P001 从作品 P001 派生，作品 ID 与选题 ID 有关联但不是同一个字段。

`prepare` 只做格式转换，把来源标记成课程样例，不会自动做选题判断。换成真实资料时，须连同 `source_type`、`source_ref` 和观察日期一起核对，不能把模拟数据伪装成真实观察。

## 2. 坏输入不会写坏候选池

先保存对照，再导入错误日期：

```bash
cp outputs/candidates.csv outputs/candidates.before.csv
.venv/bin/python lessons/W03/topics.py add outputs/candidates.csv lessons/W03/inbox.bad.csv
echo $?
cmp outputs/candidates.before.csv outputs/candidates.csv
```

预期提示日期错误、退出码 1；`cmp` 无输出、退出码 0，原池逐字节不变。修复副本中的日期后，换一个导入文件名再尝试。同 ID 不同内容、不同 ID 相同标题都要求人工核对；只有完全相同的记录才跳过。正常导出不会覆盖已有 Markdown，重跑请换文件名。

代码阅读顺序：`read_rows` 校验→`add` 在内存中合并→`write_pool` 写同目录临时文件并替换。校验失败发生在写入前。单人课堂顺序运行即可，本例没有多进程同时写入的锁，不能当作多人数据库。

## 3. 自主修改

在 `pick` 生成的 Markdown 中增加一行 `- 下步核对：标题与来源是否一致`，保持原来的 ID 和来源字段。另存为 `outputs/topic.review.md`，用 `diff outputs/topic.md outputs/topic.review.md` 检查只多了预期内容。`diff` 有差异时退出码 1 是正常结果。不要通过改原 ID 绕过重复校验。

## 4. 口播稿合规与句式检查及 TTS 读音转写（第 06 节必做）

在学员仓库根目录运行 `publish_check.py`，对导出的 `outputs/topic.md` 执行合规红线（涉医词、极限词、站外导流词）、去 AI 词表、句式结构与入口标题 `≤30` 字检查，并自动把 `0.80 g/100mL`、`GB/T 18186-2025` 等斜杠与编号转写成 TTS 不会误读的中文读法：

```bash
cd "$HOME/cua-camp"
.venv/bin/python lessons/W03/publish_check.py --topic outputs/topic.md --mode pass \
  --receipt evidence/artifacts/week1/script_gate.json --tts-out outputs/script.tts.txt
.venv/bin/python lessons/W03/publish_check.py --topic outputs/topic.md --mode redline \
  --receipt evidence/artifacts/week1/redline_block.json; echo $?
```

预期：`--mode pass` 退出码 `0`，生成 `status=verified` 的回执与中文读法文件 `outputs/script.tts.txt`；`--mode redline` 命中违规红线与 AI 套话后立即拦停，退出码 `2`，生成 `status=blocked` 回执且不写出 TTS 文本。

## 验收与参考

**必做提交**统一按第 1 周个人题面执行：用个人题面参数跑通 `works.py`、`works_kw.py`、`topics.py` 与 `publish_check.py`（产出 `evidence/artifacts/week1/script_gate.json`、`redline_block.json` 及 `outputs/v/script.tts.txt`）、交 3 张真实锚点查证卡、整理不超过一页的 4 小节 `evidence/week1.md`（实际环境 / 失败与修复 / 自主修改 / AI 使用台账），并用 `.venv/bin/python "$MATERIALS/配套代码/grading/grade.py" --repo . --week 1` 本地自查。

原容器桌面独立练习脚本 `lab_input.py` 保留在目录中供第 2 周启动容器沙箱后选做体验；正式原生桌面坐标与控件树实验统一在第 2 周容器沙箱内进行。
