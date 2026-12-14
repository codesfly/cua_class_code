# 02 · Python 与作品数据筛选

> 对应 6 周课第 1 周第 05 节前半段。先完成 [01 工作台初始化](../01-工作台与沙箱/README.md)。本节只处理提供的离线静态数据，不采集外部网站、不操作鼠标、不需要调用模型。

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

预期只保留 P001。然后**复制一份新文件** `cp lessons/W02/works.py lessons/W02/works_kw.py`（保留原版 `works.py` 不动，供 `grade.py` 复跑基线），在 `works_kw.py` 里增加 `--keyword` 可选参数，使 `select_works` 只保留 `work["plays"] >= min_plays and (keyword is None or keyword in work["title"])` 的记录，用新输出名 `outputs/gb.json` 传入 `--min-plays 1000 --keyword 国标` 运行，预期只保留 P001。解释 P003 为什么被排除。下一节选题池仍使用原来的 `outputs/selected.json`。

## 故障练习

```bash
.venv/bin/python lessons/W02/works.py lessons/W02/works.bad.json outputs/bad.json
echo $?
```

预期 `[停] 第 1 条缺少有效字段 title`，退出码 1，`outputs/bad.json` 不存在。不要把报错当作空结果。打开坏输入副本补上标题，另存 `lessons/W02/works.fixed.json`，用新输出名运行并解释修复。

## 作业与交接

随堂实验记录可先记在 `evidence/w02.md`；**必做提交**统一按个人题面生成 `variant/`、另存 `lessons/W02/works_kw.py`，提炼 4 小节 `evidence/week1.md`（实际环境 / 失败与修复 / 自主修改 / AI 使用台账）并执行 `.venv/bin/python "$MATERIALS/配套代码/grading/grade.py" --repo . --week 1` 本地自查。下游 `topics.py` 读取 `outputs/selected.json`，其中的 `work_id` 和 `source_ref` 必须保留。

旧鼠标示例 `w2_demo.py`、`w2_homework.py`、`check_display.py` 留作历史参考，不是新版作业入口。
