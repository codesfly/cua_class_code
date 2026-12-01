# W2 · Python 与作品数据

> 对应 6 周课第 1 周（06–07 节），主线作业见 第 1 周综合作业。先完成 [W1 初始化](../01-工作台与沙箱/README.md)。本周只处理提供的静态数据，不采集网站、不操作鼠标、不需要模型。

## 文件与字段

- `works.py`：读取与校验、筛选、保存三步。重点读 `select_works`，命令行和文件处理由课件先提供，W3 再拆解。
- `works.example.json`：三条模拟作品，P001=1800、P002=500、P003=1200 次播放。
- `works.second.json`：第二组模拟作品，P101=2100、P102=900。
- `works.bad.json`：故意缺少 `title` 的坏输入。
- `w2_cheatsheet.md`：本周语法速查。

`work_id` 是稳定身份，`title` 是可读标题，`plays` 是模拟整数，`source_ref` 是课程来源标记。`course:P001` 不是公开作品链接。播放阈值只用来练条件判断，不代表选题一定有价值。

## 在学员仓库运行

重开终端先执行 `cd "$HOME/cua-camp"`；如果 W1 换过位置，使用自己记录的路径。

```bash
.venv/bin/python lessons/W02/works.py lessons/W02/works.example.json outputs/selected.json
.venv/bin/python lessons/W02/works.py lessons/W02/works.second.json outputs/second.json
cat outputs/selected.json
```

第一次预期保留 2 条，ID 为 P001、P003；第二次保留 1 条，ID 为 P101。顺序沿用输入，不按播放量排序。输出已存在会 `[停]`，请换名字保留前后版本。

先手算阈值从 1000 改成 1500 的结果，再运行：

```bash
.venv/bin/python lessons/W02/works.py lessons/W02/works.example.json outputs/high.json --min-plays 1500
```

预期只保留 P001。然后打开 `lessons/W02/works.py`，把 `select_works` 中的条件改为 `work["plays"] >= min_plays and "国标" in work["title"]`，用新输出名 `outputs/gb.json` 再跑默认阈值，预期只保留 P001。解释 P003 为什么被排除。保留代码差异，W3 仍使用原来的 `outputs/selected.json`。

## 故障练习

```bash
.venv/bin/python lessons/W02/works.py lessons/W02/works.bad.json outputs/bad.json
echo $?
```

预期 `[停] 第 1 条缺少有效字段 title`，退出码 1，`outputs/bad.json` 不存在。不要把报错当作空结果。打开坏输入副本补上标题，另存 `lessons/W02/works.fixed.json`，用新输出名运行并解释修复。

## 作业与交接

随堂实验记录可先记在 `evidence/w02.md`（6 周选做归档见 W2 选做归档）；**6 周课必做提交**统一按 第 1 周综合作业 生成个人题面、另存 `lessons/W02/works_kw.py`，提炼 4 小节 `evidence/week1.md`（实际环境 / 失败与修复 / 自主修改 / AI 使用台账）并执行 `.venv/bin/python "$MATERIALS/配套代码/grading/grade.py" --repo . --week 1` 本地自查。W3 读取 `outputs/selected.json`，其中的 `work_id` 和 `source_ref` 必须保留。

旧鼠标示例 `w2_demo.py`、`w2_homework.py`、`check_display.py` 留作历史参考，不是新版作业入口。
