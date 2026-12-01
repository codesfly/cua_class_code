# W3 · 文件、异常、去重与首次桌面输入

> 对应 6 周课第 1 周（08–10 节），主线作业见 第 1 周综合作业。沿用 [W2](../02-作品数据筛选/README.md) 的 `outputs/selected.json`，在 W1 建立的学员仓库运行。选题模块改编自原 12 周版 `W03/topics.py`；桌面练习只在课程容器运行。

## 1. 从作品到选题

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

## 4. 在隔离桌面自动输入

宿主从学员仓库启动沙箱：

```bash
docker compose -f sandbox/docker-compose.yml start
```

打开本机沙箱桌面，在**沙箱内终端**运行：

```bash
/config/cua-venv/bin/python /lessons/W03/lab_input.py --mode auto --output /work/w03-auto.json
```

程序打开自己的输入窗口，3 秒后通过 PyAutoGUI 点击输入框并输入 T-P001，再读取控件内容验证。请勿在倒计时中切窗口；鼠标若已经在屏幕角落会直接急停，先手动移离。预期 `status=verified` 且 `actual=T-P001`。这里只使用本程序提供的坐标，W4 再学习通用定位与缩放。

关掉练习窗口，再做急停：

```bash
/config/cua-venv/bin/python /lessons/W03/lab_input.py --mode stop --output /work/w03-stop.json
```

这一模式实际把容器鼠标移到角落，再尝试输入，触发 `FailSafeException`。预期 `status=stopped`、`actual` 为空、退出码 2，不重试、不写字。关闭窗口后手动把鼠标移离角落，才开始下一次练习。也可在等待时按 Esc 停止。

第一次创建窗口到验证最多 60 秒。缺依赖、错误焦点、人工关闭都不能记成成功；W1 的依赖安装步骤见对应 README。`--close-after-result` 可在批量验收时自动关掉本次练习窗口，普通上课不必加。

宿主查看：

```bash
cat private/lab/w03-auto.json
cat private/lab/w03-stop.json
docker compose -f sandbox/docker-compose.yml stop
```

把文字记录摘录到 `evidence/w03.md`，不提交整个沙箱数据目录。源数据来自 W2，输出 `topic.md` 与选题池交给 W4–W8 贯穿项目。

## 验收与参考

**6 周课必做提交**统一按 第 1 周综合作业 执行：用个人题面跑通数据链与容器桌面回执（`evidence/artifacts/week1/auto.json`、`stop.json`）、交 3 张查证卡、整理不超过一页的 4 小节 `evidence/week1.md`（实际环境 / 失败与修复 / 自主修改 / AI 使用台账），并用 `.venv/bin/python "$MATERIALS/配套代码/grading/grade.py" --repo . --week 1` 本地自查。参考 [PyAutoGUI 急停说明](https://pyautogui.readthedocs.io/en/latest/#fail-safes)：急停异常必须退出，不能被宽泛的重试捕获。

旧 `w3_demo.py` / `w3_homework.py` 是旧录屏资料，已补急停透传；新版主线使用本页的数据脚本和独立窗口，不再用批量任意坐标点击作基础作业。
