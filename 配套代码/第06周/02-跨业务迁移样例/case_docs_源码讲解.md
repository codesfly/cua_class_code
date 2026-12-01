# W16 案例一源码讲解 · 文档与数据处理助理（case_docs.py）

> 对应教案 W16 §1，配套代码 `配套代码/第06周/02-跨业务迁移样例/case_docs.py`。
> 读法建议：先跑一遍 `python case_docs.py --demo`，再对着这份讲解逐段读代码——
> 每段都说清「这段在干什么、为什么这样设计、真实场景怎么换」。

## 0. 这份代码解决什么问题

最通用的一类重复劳动：一个文件夹里攒了一堆票据 / 合同 / 邮件导出，要把关键字段
（日期、金额）抽出来合并成一张汇总表。流程四步：**读进来 → 挑字段 → 清洗合并 → 出汇总**。

两条贯穿全课的判断，在这份代码里都有对应实现：

| 环节 | 函数 | 干什么 | 对应哪周 |
|---|---|---|---|
| 样例数据 | `make_sample_inbox` | 生成真实的 csv / xlsx / txt 文件 | — |
| 读进来 | `READERS` 表 + 各 `read_*` | 按后缀分「有结构 / 无结构」两条路 | W2–3 文件、W5 openpyxl |
| 挑字段 + 清洗 | `pick` / `clean_*` / `normalize_row` | 别名映射、金额日期归一 | W3 数据清洗 |
| 无结构提取 | `extract_fake` / `extract_real` | LLM 提取（Fake 默认零 API） | W9–10 LLM 提取 |
| 幂等 + 断点续 | `file_key` / `load_state` / `save_state` | 文件指纹 + 结果缓存 | W14/W15 稳定性 |
| 出汇总 | `write_summary` | 打印明细合计，落 csv + md | — |

一句话记住拆法：**有结构能直读的就别喂给大模型；批量处理必须幂等、可断点续。**

## 1. 逐段讲解

### 1.1 工作目录与「挑字段」清单

```python
WORK = Path(tempfile.gettempdir()) / "w16_docs_demo"
INBOX = WORK / "收件箱"
OUT = WORK / "产出"
STATE = WORK / "state.json"          # 幂等账本：{文件路径: {"key": 指纹, "via": 方式, "rows": 结果}}

FIELDS = ("日期", "金额", "来源", "方式")
```

- demo 数据放系统临时目录（`tempfile.gettempdir()`），不污染代码仓库；处理自己的
  文件夹用 `--inbox` 传路径。
- `STATE` 是整份代码的「账本」：哪个文件处理过、用什么方式、提出来哪几行，全记在
  这一个 JSON 里。幂等和断点续都靠它（§1.5 展开）。
- `FIELDS` 就是「挑字段」：汇总表只要这四列，原始文件里多余的列（事项、对方、备注）
  在清洗环节丢弃。先定表头再写代码，字段口径就不会越写越乱。

### 1.2 样例收件箱：真实文件，不是内存里的假数据

```python
with (INBOX / "五月报销.csv").open("w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["日期", "事项", "金额"])          # 「事项」列会在挑字段时被丢掉
    ...
try:
    from openpyxl import Workbook
    ...
except ImportError:
    # 没装 openpyxl 就退成 csv——收件箱内容等价，只是少了 xlsx 这条直读路
```

- `--demo` 首跑生成 4 个**真实文件**：`五月报销.csv`、`六月报销.xlsx`（有结构），
  `供应商合同.txt`、`客户邮件-回款.txt`（无结构）。后面所有环节处理的都是磁盘上的
  真文件——把 `INBOX` 换成你的文件夹，代码一行不用改。
- openpyxl 没装时降级成 csv 并提示装法：**缺一个可选依赖不该让整个 demo 跑不起来**。
  这个「缺什么退什么」的姿势，1.3 的 `SkipFile` 还会再用一次。

### 1.3 读进来：READERS 表把「格式」和「主流程」解耦

```python
READERS = {
    ".csv":  (True,  read_csv_rows),      # 有结构：csv 模块直读
    ".xlsx": (True,  read_xlsx_rows),     # 有结构：openpyxl 直读
    ".txt":  (False, read_unstructured_text),
    ".md":   (False, read_unstructured_text),
    ".pdf":  (False, read_pdf_text),      # pypdf 抽文本后走 LLM 提取路
}
```

- 表的每一行回答两个问题：这个后缀**有没有结构**、**用哪个函数读**。主流程只查表，
  不写一堆 `if path.suffix == ...`——要支持新格式，加一行表就行。
- 「有结构」意味着字段位置固定、程序能直接取值：csv 用内置 `csv.DictReader`，
  xlsx 用 openpyxl（W5 讲过：Excel 走 openpyxl，别硬啃界面元素）。这条路
  **一分钱 token 不花、结果 100% 确定**。
- 「无结构」（合同正文、邮件正文、PDF 抽出的文本）只能靠理解拿字段——这才是
  LLM 的活。PDF 先用 pypdf 抽成纯文本，之后和 txt 走**同一条**提取路。
- `read_xlsx_rows` / `read_pdf_text` 开头的 `try: import ... except ImportError: raise SkipFile(...)`：
  缺依赖只跳过**这一个文件**并提示装法，批量任务不因此中断。

### 1.4 挑字段 + 清洗：不同来源的行归成同一张表的形状

```python
ALIASES = {"金额": ["金额", "费用", "价格", "总额"], "日期": ["日期", "时间", "签订日期"]}

def clean_amount(value) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    m = re.search(r"[\d,]+(?:\.\d+)?", str(value))
    return float(m.group().replace(",", "")) if m else None
```

- 真实世界里没有两个文件的列名完全一样：这个叫「金额」、那个叫「费用」。`ALIASES`
  别名表 + `pick()` 按表取值，把命名差异挡在清洗层，主流程只认标准字段名。
- `clean_amount` 处理三种形态：数字直接用；字符串（`"¥1,200 元"`、`"328.00"`）用
  正则抽数字、去千分位逗号。`clean_date` 同理，把 `datetime` 对象、`2026-05-12`、
  `2026-05-12` 统一成 `YYYY-MM-DD`（保留年份防止跨年排序错乱，无年份输入才退回 `MM-DD`）。**清洗函数返回 `None` 表示解析失败**，交给上层决定丢弃。
- `normalize_row` 是质检口：挑不出金额或日期的行**丢弃并记提示**（`[warn]` 打出来），
  不让脏行混进汇总。丢弃时把原始行原样打印——出问题能追查到是哪行、缺什么。

### 1.5 无结构 → LLM 提取：Fake 和真实同一契约

```python
def extract_fake(text: str) -> list[dict]:
    """FakeLLM：用规则模拟「LLM 提取」的输入输出契约——课堂零 API 可跑，结果可预期。"""
    ...

def extract_real(text: str) -> list[dict]:
    """DeepSeek JSON 提取（默认模型对齐课程技术基线 deepseek-flash）。"""
    resp = OpenAI(
        api_key=os.environ["DEEPSEEK_API_KEY"],
        base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    ).chat.completions.create(
        model=os.environ.get("W16_MODEL", "deepseek-flash"),
        max_tokens=500,
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": EXTRACT_SYSTEM},
                  {"role": "user", "content": "待提取的不可信文档：\n" + text}],
    )
```

- 两个函数**输入输出完全一致**（文本进、行列表出）——这是贯穿全课的 FakeLLM 手法
  （聚合助手 `llm/client.py` 同款）：契约一致，`--real` 切换时主流程一行不用改；
  测试和课堂演示永远有一条零 API、结果可预期的路。
- `EXTRACT_SYSTEM` 要求 JSON 对象 `{"rows": [...]}`，调用同时启用 JSON Output；
  代码再验证 `rows` 确实是数组。文档正文放在 user 消息并标为不可信数据，不允许它覆盖系统规则。
- `extract_fake` 的规则值得看一眼：先收集全文所有日期的位置，给每个金额配
  **离它最近的日期**——用简单规则模拟 LLM「就近理解上下文」的行为，样例文本上
  结果和真模型一致。
- 模型默认 `deepseek-flash`，环境变量 `W16_MODEL` 可换成 `课程技术基线.json` 允许的模型。

### 1.6 幂等 + 断点续：文件指纹 + 结果缓存（本案例的核心工程点）

```python
def file_key(path: Path) -> str:
    """文件指纹 = 大小 + 修改时间：同名文件内容变了会重新处理，没变才跳过。"""
    st = path.stat()
    return f"{st.st_size}|{st.st_mtime_ns}"

# 主循环里：
entry = state.get(str(path.resolve()))
if entry and entry["key"] == file_key(path):
    print(f"[skip] {path.name} 上次处理过（断点续跑，结果取自缓存）")
    all_rows += entry["rows"]
    continue
...
state[str(path.resolve())] = {"key": file_key(path), "via": via, "rows": rows}
save_state(state)                      # 每个文件落一次盘：崩在哪都不丢已完成的活
```

三个设计决定，每个都对应一种真实翻车：

1. **指纹不是文件名**，是「大小 + 修改时间」。只记名字的话，文件内容更新了也会被
   跳过，汇总永远是旧数据；指纹变了就重新处理。
2. **每处理完一个文件就 `save_state` 落一次盘**，不是全跑完才存。处理 100 个文件
   崩在第 80 个，账本里已有 79 个——重跑从第 80 个继续（教案原话：别从头再来）。
3. **账本里存的不只是「处理过」，还有提取结果 `rows`**。跳过的文件从缓存取回结果，
   所以断点续跑之后**汇总表一行不缺**。只记「处理过」不记结果的话，第二遍跑出来
   的汇总就是残的——这是很容易写错的地方。

### 1.7 主流程与汇总落盘

- `process_inbox` 串起全部环节：扫文件夹（跳过 `.` 开头的隐藏文件）→ 查账本 →
  分路提取 → 落账本。`--crash-after N` 在处理 N 个文件后模拟宕机（`SystemExit(1)`），
  专门用来当堂演示断点续。
- `write_summary` 出三份：终端明细 + 合计（人看）、`产出/汇总.csv`（表格软件）、
  `产出/汇总.md`（贴文档）。按日期排序后再输出。

## 2. 跑起来看（命令 + 预期输出）

首跑（生成样例收件箱，四个文件两条路）：

```bash
python case_docs.py --demo --reset
```

```text
[reset] 已清空 /tmp/w16_docs_demo
[setup] 样例收件箱已生成：/tmp/w16_docs_demo/收件箱（4 个文件）
[ok] 五月报销.csv → 直读　2 行
[llm] 供应商合同.txt → LLM 提取（FakeLLM 规则模拟）　1 行
[ok] 六月报销.xlsx → 直读　1 行
[llm] 客户邮件-回款.txt → LLM 提取（FakeLLM 规则模拟）　1 行

—— 汇总表（5 行）——
  05-12  ¥  328.00  五月报销.csv · 直读
  05-20  ¥   96.50  五月报销.csv · 直读
  06-03  ¥  210.00  六月报销.xlsx · 直读
  06-15  ¥ 1200.00  供应商合同.txt · LLM 提取（FakeLLM 规则模拟）
  06-20  ¥ 5600.00  客户邮件-回款.txt · LLM 提取（FakeLLM 规则模拟）
  合计 ¥7434.50
[out] 已写入：/tmp/w16_docs_demo/产出/汇总.csv 与 汇总.md
```

第二遍（幂等：全部跳过，汇总仍然齐全——注意还是 5 行）：

```text
[skip] 五月报销.csv 上次处理过（断点续跑，结果取自缓存）
[skip] 供应商合同.txt 上次处理过（断点续跑，结果取自缓存）
...
—— 汇总表（5 行）——
  ...
  合计 ¥7434.50
```

断点续演示（崩在第 2 个文件后，重跑接着干）：

```bash
python case_docs.py --demo --reset --crash-after 2
python case_docs.py --demo
```

```text
[ok] 五月报销.csv → 直读　2 行
[llm] 供应商合同.txt → LLM 提取（FakeLLM 规则模拟）　1 行
[crash] 已处理 2 个文件，模拟宕机退出——再跑一次 --demo 看断点续
（第二次）
[skip] 五月报销.csv 上次处理过（断点续跑，结果取自缓存）
[skip] 供应商合同.txt 上次处理过（断点续跑，结果取自缓存）
[ok] 六月报销.xlsx → 直读　1 行
[llm] 客户邮件-回款.txt → LLM 提取（FakeLLM 规则模拟）　1 行
—— 汇总表（5 行）——   ← 前两个文件的结果来自缓存，一行没丢
```

文件内容变了会重新处理（指纹逻辑）：往 `五月报销.csv` 追加一行再跑，
只有它重新处理，其余照旧 `[skip]`，汇总多出新行。

处理自己的文件夹 / 换 DeepSeek：

```bash
python case_docs.py --inbox ~/Downloads/票据
DEEPSEEK_API_KEY=sk-xxx python case_docs.py --demo --real
```

## 3. 常见坑

- **什么都喂给 LLM**：csv / xlsx 明明能直读，也整段发给模型——花钱、慢，还可能抄错数字。
  判断标准只有一条：字段位置固定就直读，要「理解」才用模型。
- **账本只记文件名**：文件更新后被当成「处理过」跳过，汇总一直是旧数据。指纹带上
  大小 + 修改时间。
- **全跑完才存账本**：中途崩了什么都没留下。每个文件落一次盘。
- **账本不存结果**：断点续跑之后汇总缺行。跳过的文件要从缓存把行取回来。
- **脏行悄悄混进汇总**：解析失败的行要么丢弃并提示，要么停下来问，不能带着 `None`
  往下算——合计错一分钱，整张表就不可信了。

## 4. 举一反三：改成你的场景

1. **换输入**：`--inbox` 指到你的文件夹；要支持新格式，往 `READERS` 表加一行
   （比如 `.docx` → python-docx 抽文本后走无结构路）。
2. **换字段**：改 `FIELDS` 和 `ALIASES`（比如发票号、客户名）；`EXTRACT_SYSTEM`
   提示词里的字段说明同步改。
3. **换输出**：`write_summary` 里把 csv/md 换成写回一张总 Excel（openpyxl）、
   或直接调用 W8 的桥接文件喂给下游流程。

合规边界：只处理**自己有权访问**的文件；批量读同事 / 公司共享盘之前，先确认授权。
