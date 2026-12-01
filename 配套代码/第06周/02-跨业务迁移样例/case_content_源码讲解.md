# W16 案例二源码讲解 · 个人内容生产流水线（case_content.py）

> 对应教案 W16 §3，配套代码 `配套代码/第06周/02-跨业务迁移样例/case_content.py`。
> 读法建议：先跑 `python case_content.py --demo`（审核时按 `n` 也行），
> 再对着这份讲解逐段读代码。

## 0. 这份代码解决什么问题

把「选题 → 写稿 → 排版 → 发布」这条内容生产线交给 Agent，但**最后一下永远让人点**。
八个环节，每个环节一个函数：

| 环节 | 函数 | 干什么 | 对应哪周 |
|---|---|---|---|
| ① 采集选题 | `SAMPLE_CANDIDATES` / `fetch_feed` | 内置样例 + 可选真 RSS | W6/W7 采集 |
| ② 选题打分 | `score_topic` / `pick_topic` | 可解释的加权评分 | — |
| ③ LLM 起草 | `draft_fake` / `draft_real` | Fake 默认零 API / DeepSeek | W10 |
| ④ 去 AI 味 | `de_ai_polish` | 规则清洗高频 AI 味模式 | — |
| ⑤ 排版 + AI 标识 | `layout` | front matter + 合规标识 | — |
| ⑥ 存草稿 | `save_draft` | 自增编号、不覆盖 | — |
| ⑦ 人工审核闸 | `review_gate` | 发布 = 总是审批；EOF fail-closed | W11 审批闸 |
| ⑧ 发布 + 台账 | `publish` | 挪目录 + 留痕 | W15 轨迹习惯 |

一句话记住拆法：**流水线每个环节独立成函数；发布是外向不可逆动作，总是审批。**

## 1. 逐段讲解

### 1.1 采集选题：内置样例 + 可选真 RSS

```python
SAMPLE_CANDIDATES = [
    {"title": "Agent 把我一天的报销单全处理完了", "source": "样例·科技热榜", "heat": 92, "age_days": 0},
    ...
]

def fetch_feed(url: str) -> list[dict]:
    with urllib.request.urlopen(url, timeout=10) as resp:
        root = ET.fromstring(resp.read())
```

- 候选选题的数据形状固定：`title / source / heat / age_days`。内置样例零网络可跑；
  `--feed` 给个 RSS/Atom 地址就换成真数据——**用标准库拉取解析，不引第三方依赖**。
- RSS 里没有「热度」字段，`heat` 记 `None`，打分时按中位数处理；拿不到发布时间就记
  0 天。**拿不到的数据如实标「不知道」，别编一个数出来**——编出来的热度会把打分带歪。
- 主流程里 `fetch_feed` 失败（断网、地址错）会 `[warn]` 后退回内置样例：采集环节
  挂了不该把整条流水线拖死（W14 失败隔离的习惯）。
- 真实版升级方向：换成 W6 Playwright 抓热榜页（热度、时间都能拿全）、或接多个
  订阅源合并候选。

### 1.2 选题打分：可解释的规则，不靠感觉

```python
def score_topic(c: dict) -> tuple[float, str]:
    match_score = min(match, 2) / 2 * 100                 # 命中 2 个方向词就算满分
    heat_score = c["heat"] if c["heat"] is not None else 50
    fresh_score = max(0, 100 - c["age_days"] * 30)
    total = match_score * 0.5 + heat_score * 0.3 + fresh_score * 0.2
```

- 打分 = **方向匹配 50% + 热度 30% + 新鲜度 20%**。维度、权重全摆在代码里，
  `pick_topic` 把整张评分表打印出来——「为什么选了这题」有据可查，将来复盘
  数据的时候能对着改权重。
- `MY_DIRECTION` 是账号方向关键词（换成你自己的）；标题命中 2 个方向词记满分，
  避免一个超长标题靠堆词刷分。
- 想换标准（比如加「和最近 3 条不撞题」的去重项）只改这一个函数，流水线其它环节不动
  ——这就是环节拆成函数的好处。

### 1.3 LLM 起草：Fake 初稿故意带 AI 味

```python
def draft_fake(topic: str) -> str:
    """FakeLLM：按模板拼一篇「初稿」。故意带几处典型 AI 味（万能开场、首先/其次/
    总之、空话词），让下一环节「去 AI 味」有活干——真实 LLM 初稿常见的就是这些毛病。"""
    return (
        "在当今快速发展的时代，值得注意的是，重复劳动正在被 Agent 接走。\n\n"
        "首先，把要处理的单据丢进一个文件夹；其次，……"
    )
```

- Fake 初稿**故意写得有 AI 味**——不是偷懒，是为了让 ④ 的清洗环节在 demo 里
  有真实的活干。真实 LLM 初稿最常见的毛病就是这几类：万能开场、教程腔连接词、空话词。
- `draft_real` 是 DeepSeek 起草（`W16_MODEL` 默认 `deepseek-flash`）；`DRAFT_SYSTEM`
  提示词把课程内容铁律写进去了：第一句给结论、用具体动作和数字、结尾不喊口号。
  提示词写清楚要什么，比拿到稿再改省得多。

### 1.4 去 AI 味：洗掉什么都报出来

```python
AI_PATTERNS: list[tuple[str, str, str]] = [
    (r"在当今[^，。]{0,12}的?时代，?", "", "万能开场「在当今…的时代」"),
    (r"(首先|其次|再次|最后|总之)，", "", "教程腔连接词「首先/其次/总之」"),
    (r"值得注意的是，?", "", "空话词「值得注意的是」"),
    ...
]
```

- 每条模式三元组：**正则、替换、人话说明**。命中几处、洗掉的是什么，全部
  `[polish]` 打出来——清洗是个「黑手」环节，必须让人看得见它动了什么。
- 规则只治高频硬伤（完整清单见课程 de-AI-writing 的 24 种模式）；成稿质量最终
  靠人审那一眼——这也是 ⑦ 审核闸存在的另一个理由。
- 收尾的 `re.sub(r"^[，、；。 \t]+", "", text, flags=re.M)` 清理删词后行首残留的
  标点。注意字符类里**不能放 `\s`**——`\s` 含换行符，会把段落间的空行吃掉。
  这是写这份代码时真踩过的坑，原样留给你。

### 1.5 排版 + AI 标识：合规不靠人记

```python
def layout(topic: str, body: str) -> str:
    return (
        f"---\ntitle: {topic}\ndate: {today}\nstatus: draft\n---\n\n"
        f"# {topic}\n\n{body}\n\n"
        f"（配图位：封面图 1 张，接素材库或文生图后替换）\n\n"
        f"---\n*本文由 AI 辅助生成*\n"
    )
```

- AI 标识不是可选项：《人工智能生成合成内容标识办法》（2025-09-01 施行）要求 AI
  生成内容显式标识。**写死在排版函数里，不靠发稿的人记得**——合规动作能自动化的
  就自动化。
- 配图位先占坑：真实版接素材库或文生图，AI 生成的图同样属于标识范围。

### 1.6 存草稿：编号这种小事也有坑

```python
def save_draft(content: str) -> Path:
    """编号取「草稿箱 + 已发布」两边的最大号 +1——发布把文件挪走，只数草稿箱会把
    编号发回去，下一次发布就覆盖旧稿。"""
    used = [int(m.group(1)) for d in (DRAFTS, PUBLISHED) if d.exists()
            for p in d.glob("draft-*.md") if (m := re.match(r"draft-(\d+)\.md$", p.name))]
    path = DRAFTS / f"draft-{max(used, default=0) + 1:03d}.md"
```

- 第一版实现是 `len(草稿箱) + 1`——发布会把文件挪去 `已发布/`，草稿箱数量回落，
  编号跟着回落，下一次发布就**覆盖已发布的旧稿**。改成扫两个目录取最大号。
- 教训通用：**编号 / 命名逻辑要考虑「动作会改变目录状态」**。凡是「数数取下一个」
  的写法，都问一句：有没有操作会让数变小？

### 1.7 人工审核闸：发布 = 外向不可逆 = 总是审批

```python
def review_gate(path: Path, content: str) -> bool:
    ...
    try:
        ans = input("[人工审核] 确认发布这篇草稿吗？[y/N] ").strip().lower()
    except EOFError:
        print("[hold] 无人值守（EOF）→ fail-closed：不发布，草稿保留待人工处理")
        return False
    return ans == "y"
```

- 这是全案例的**铁律环节**（W11 分级审批的 ALWAYS 档）：内容发出去收不回来，
  Agent 做到存草稿，发布必须等一个明确的 `y`。
- 三种输入三种结果，只有 `y` 放行：`n` / 回车 = 不发；**EOF（无人值守，比如
  被 cron 调起、stdin 关闭）= fail-closed 不发**——和聚合助手 cron 下「敏感项
  100% 过闸」同一条语义。默认拒绝，永远比默认放行安全。
- 审核前先打印草稿预览（前 8 行 + 全文路径）：让人**看到内容再决定**，
  不是盲点确认框。

### 1.8 发布 + 台账：外向动作必须留痕

```python
def publish(path: Path) -> None:
    shutil.move(path, target)
    with LEDGER.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"time": ..., "file": target.name}, ...) + "\n")
```

- 样板的「发布」= 挪进 `已发布/` + 台账记一笔（jsonl 追加，W15 轨迹的习惯）：
  发过什么、什么时候发的，出问题能查。
- 真实版把 `shutil.move` 换成平台动作，注释里给了三条路：公众号草稿箱 API
  （平台后台还有一道人工群发闸）、自有博客 git push、无接口平台走 W6 Playwright
  填后台表单。**不管哪条路，前面的审核闸都不能省。**

## 2. 跑起来看（命令 + 预期输出）

完整流水线（批准发布）：

```bash
python case_content.py --demo --reset
```

```text
—— 选题评分（方向 50% + 热度 30% + 新鲜度 20%）——
   72.6  Agent 把我一天的报销单全处理完了（样例·科技热榜｜方向 50 · 热度 92 · 新鲜 100）
   46.4  三款降噪耳机横评（样例·数码榜｜方向 0 · 热度 88 · 新鲜 100）
   40.5  用自动化脚本管住我的浏览器标签页（样例·社区周刊｜方向 50 · 热度 45 · 新鲜 10）
   32.3  本地优先软件为什么值得关注（样例·订阅源｜方向 0 · 热度 61 · 新鲜 70）
[pick] 选题：Agent 把我一天的报销单全处理完了
[draft] 起草（FakeLLM 模板，故意带 AI 味）
    [polish] 洗掉 1 处：万能开场「在当今…的时代」
    [polish] 洗掉 4 处：教程腔连接词「首先/其次/总之」
    [polish] 洗掉 1 处：空话词「值得注意的是」
    [polish] 洗掉 1 处：空话词「不难发现」
[ok] 已存草稿：/tmp/w16_content_demo/草稿箱/draft-001.md

—— 草稿预览（前 8 行）——
  │ ---
  │ title: Agent 把我一天的报销单全处理完了
  ...
[人工审核] 确认发布这篇草稿吗？[y/N] y
[publish] 已发布：/tmp/w16_content_demo/已发布/draft-001.md（台账 +1：发布台账.jsonl）
```

拒绝路（`n` → 只存草稿不发）：

```bash
printf "n\n" | python case_content.py --demo
```

```text
[人工审核] 确认发布这篇草稿吗？[y/N] [hold] 未发布，草稿保留——拒绝也是合法结果，Agent 不越权硬发
```

无人值守路（EOF → fail-closed）：

```bash
python case_content.py --demo < /dev/null
```

```text
[人工审核] 确认发布这篇草稿吗？[y/N] [hold] 无人值守（EOF）→ fail-closed：不发布，草稿保留待人工处理
```

接真 RSS 选题 / 指定选题 / DeepSeek 起草：

```bash
python case_content.py --demo --feed https://hnrss.org/frontpage   # 真候选进评分表
python case_content.py --demo --topic "沙箱里跑 Agent 的三个理由"   # 跳过采集打分
DEEPSEEK_API_KEY=sk-xxx python case_content.py --demo --real
```

## 3. 常见坑

- **Agent 直连发布接口**：跑通了忍不住把审核闸删掉「反正稿子都对」——发错一篇的
  代价比省下的一次点击大得多。发布 = 总是审批，没有例外。
- **无人值守默认放行**：cron 里 `input()` 拿不到输入，有人图省事 try 住之后返回
  `True`——方向反了。拿不到人的答复 = 不发（fail-closed）。
- **AI 标识靠自觉**：标识写进排版函数，不靠发稿时想起来。
- **选题靠感觉**：没有评分表，三个月后完全说不清「当时为什么做这题」。维度权重
  写进代码，复盘才有抓手。
- **清洗环节不出声**：正则悄悄改了稿子没人知道改了哪。黑手环节必须打日志。

## 4. 举一反三：改成你的场景

1. **换方向**：改 `MY_DIRECTION` 关键词和 `score_topic` 权重；`--feed` 换成你的
   订阅源（多个源就多调几次 `fetch_feed` 合并）。
2. **换文风**：`DRAFT_SYSTEM` 提示词按你的账号人设改；`AI_PATTERNS` 往里加你
   自己高频踩的模式。
3. **换发布目标**：`publish()` 里接你的平台——有 API 走 API，没 API 走 W6
   Playwright；台账字段加上平台名和链接。

合规边界：只发**自己有权发布**的账号；AI 生成内容（文和图）都要带标识。
