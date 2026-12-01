"""W16 · 案例二：个人内容生产流水线（完整实现）—— 采集选题 → 打分 → 起草 → 去 AI 味 → 排版 → 存草稿 → 人工审 → 发。

方法卡（照着拆你自己的场景）：
  ① 流水线拆成独立环节，每个环节一个函数：采集（W6/W7 的活）→ 选题打分（可解释的
     规则，不靠感觉）→ LLM 起草（W10）→ 去 AI 味 → 排版 → 存草稿。
  ② **发布是外向、不可逆动作 = 总是审批**（W11 分级审批的 ALWAYS 档）：Agent 只做到
     存草稿，最后一下让人点；没人在场（EOF）一律不发——fail-closed。

跑法：
  python case_content.py --demo                    # 全流水线走一遍，审核时问你 y/N
  printf "n\\n" | python case_content.py --demo     # 拒绝 → 只存草稿不发
  python case_content.py --demo < /dev/null        # 无人值守 → fail-closed 不发
  python case_content.py --demo --topic "自定选题"  # 跳过采集打分，直接从起草开始
  python case_content.py --demo --feed https://example.com/rss.xml   # 接真 RSS/Atom 源选题
  python case_content.py --demo --real             # 起草用 DeepSeek（默认 deepseek-flash）
  python case_content.py --demo --reset            # 清空工作目录重来

合规边界：AI 生成内容按《人工智能生成合成内容标识办法》（2025-09-01 施行）加显式
标识（排版环节自动加）；只发自己有权发布的账号。
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from urllib.parse import urlparse
import urllib.request
import xml.etree.ElementTree as ET


WORK = Path(tempfile.gettempdir()) / "w16_content_demo"
DRAFTS = WORK / "草稿箱"
PUBLISHED = WORK / "已发布"
LEDGER = WORK / "发布台账.jsonl"     # 发过什么、什么时候发的——外向动作必须留账（W15 轨迹的习惯）
MAX_FEED_BYTES = 2 * 1024 * 1024     # 单次 RSS/Atom 拉取体积上限 2MB

# 账号方向关键词：选题打分的「方向匹配」项按它算（换成你自己的方向）。
MY_DIRECTION = ["AI", "Agent", "自动化", "独立开发", "效率"]

# ── ① 采集选题：内置样例源 + 可选真 RSS/Atom ───────────────────────────

SAMPLE_CANDIDATES = [
    {"title": "Agent 把我一天的报销单全处理完了", "source": "样例·科技热榜", "heat": 92, "age_days": 0},
    {"title": "本地优先软件为什么值得关注",       "source": "样例·订阅源",   "heat": 61, "age_days": 1},
    {"title": "三款降噪耳机横评",                 "source": "样例·数码榜",   "heat": 88, "age_days": 0},
    {"title": "用自动化脚本管住我的浏览器标签页",   "source": "样例·社区周刊", "heat": 45, "age_days": 3},
]


def parse_feed_xml(raw_bytes: bytes, host: str = "feed") -> list[dict]:
    """安全解析 RSS/Atom XML：拦截 DOCTYPE/ENTITY 注入，正确区分 RSS 与 Atom 条目。"""
    if len(raw_bytes) > MAX_FEED_BYTES:
        raise ValueError(f"订阅源响应超过 {MAX_FEED_BYTES} 字节上限，已拦截")
    if re.search(rb"<!\s*(DOCTYPE|ENTITY)\b", raw_bytes, flags=re.IGNORECASE):
        raise ValueError("订阅源包含不安全的 XML DOCTYPE/ENTITY 声明，已拦截")
    root = ET.fromstring(raw_bytes)
    ns = {"atom": "http://www.w3.org/2005/Atom"}

    # Atom 优先精确匹配 entry/title（避免丢弃第一条真实文章）
    atom_titles = [e.text for e in root.findall(".//atom:entry/atom:title", ns) if e.text and e.text.strip()]
    if atom_titles:
        titles = atom_titles[:10]
    else:
        # RSS 2.0 优先匹配 channel/item/title
        rss_titles = [e.text for e in root.findall(".//item/title") if e.text and e.text.strip()]
        if rss_titles:
            titles = rss_titles[:10]
        else:
            raw_titles = [e.text for e in root.iter("title") if e.text and e.text.strip()]
            titles = raw_titles[1:11] if len(raw_titles) > 1 else raw_titles[:10]

    return [{"title": t.strip(), "source": host, "heat": None, "age_days": 0} for t in titles]


def fetch_feed(url: str) -> list[dict]:
    """真 RSS/Atom 采集：仅放行 http/https 协议，限制响应体积并防 XML 实体注入。"""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError(f"仅允许 http/https 订阅源地址，已拒绝：{url!r}")
    req = urllib.request.Request(url, headers={"User-Agent": "cua-camp-feed/1.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = resp.read(MAX_FEED_BYTES + 1)
    return parse_feed_xml(data, host=parsed.hostname)


# ── ② 选题打分：可解释的规则，不靠感觉 ───────────────────────────────

def score_topic(c: dict) -> tuple[float, str]:
    """打分 = 方向匹配 50% + 热度 30% + 新鲜度 20%，返回 (总分, 明细说明)。"""
    match = sum(1 for kw in MY_DIRECTION if kw in c["title"])
    match_score = min(match, 2) / 2 * 100
    heat_score = c["heat"] if c["heat"] is not None else 50
    fresh_score = max(0, 100 - c["age_days"] * 30)
    total = match_score * 0.5 + heat_score * 0.3 + fresh_score * 0.2
    detail = f"方向 {match_score:.0f} · 热度 {heat_score:.0f} · 新鲜 {fresh_score:.0f}"
    return total, detail


def pick_topic(candidates: list[dict]) -> str:
    """全部候选打分排序，取最高分；打印评分表让「为什么是它」一目了然。"""
    ranked = sorted(((score_topic(c), c) for c in candidates),
                    key=lambda x: x[0][0], reverse=True)
    print("—— 选题评分（方向 50% + 热度 30% + 新鲜度 20%）——")
    for (total, detail), c in ranked:
        print(f"  {total:5.1f}  {c['title']}（{c['source']}｜{detail}）")
    winner = ranked[0][1]
    print(f"[pick] 选题：{winner['title']}")
    return winner["title"]


# ── ③ LLM 起草（FakeLLM 默认零 API；--real 换 DeepSeek）────────────────

DRAFT_SYSTEM = (
    "你是一个人内容账号的写手。就给定选题写一篇 300 字以内的短文：\n"
    "第一句直接给结论或可拿走的东西；用具体动作和数字说话，少形容词；"
    "结尾不要喊口号。输出 Markdown 正文，不要标题外的额外说明。"
)


def draft_fake(topic: str) -> str:
    """FakeLLM：结合给定 topic 拼一篇故意带高频 AI 味的初稿，供下一环节演示清洗。"""
    clean_topic = str(topic or "").strip() or "日常重复任务自动化"
    return (
        f"在当今快速发展的时代，值得注意的是，围绕「{clean_topic}」的重复劳动正在被 Agent 接走。\n\n"
        f"首先，把「{clean_topic}」要处理的原始输入收进同一目录；其次，让 Agent 读取、挑字段、合并；"
        "最后，人只复核一张汇总表与关键异常。\n\n"
        "我上周实测：原来每天 40 分钟的整理缩到 5 分钟，"
        "步骤从 12 步减到 2 步（配置一次 + 复核一次）。\n\n"
        "总之，不难发现，这类流程越早拆清边界越省心。"
    )


def draft_real(topic: str) -> str:
    """DeepSeek 起草（默认模型对齐课程技术基线 deepseek-flash）。"""
    from openai import OpenAI

    client = OpenAI(
        api_key=os.environ["DEEPSEEK_API_KEY"],
        base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        timeout=60.0,
        max_retries=1,
    )
    resp = client.chat.completions.create(
        model=os.environ.get("W16_MODEL", "deepseek-flash"),
        max_tokens=800,
        messages=[
            {"role": "system", "content": DRAFT_SYSTEM},
            {"role": "user", "content": f"选题：{topic}"},
        ],
    )
    return (resp.choices[0].message.content or "").strip()


# ── ④ 去 AI 味：规则先洗一遍，洗掉什么都报出来 ─────────────────────────

AI_PATTERNS: list[tuple[str, str, str]] = [
    (r"在当今[^，。]{0,12}的?时代，?", "", "万能开场「在当今…的时代」"),
    (r"(首先|其次|再次|最后|总之)，", "", "教程腔连接词「首先/其次/总之」"),
    (r"值得注意的是，?", "", "空话词「值得注意的是」"),
    (r"不难发现，?", "", "空话词「不难发现」"),
    (r"赋能", "帮到", "AI 高频词「赋能」"),
]


def de_ai_polish(text: str) -> str:
    """逐条模式清洗，命中的都打印出来——学员能看见「洗掉了什么、为什么」。"""
    fixes = 0
    for pattern, repl, why in AI_PATTERNS:
        text, n = re.subn(pattern, repl, text)
        if n:
            fixes += n
            print(f"    [polish] 洗掉 {n} 处：{why}")
    if not fixes:
        print("    [polish] 未命中已知 AI 味模式")
    return re.sub(r"^[，、；。 \t]+", "", text, flags=re.M)


# ── ⑤ 排版 + AI 标识 ──────────────────────────────────────────────────

def layout(topic: str, body: str) -> str:
    """拼成待发布的 Markdown：front matter + 正文 + AI 标识。"""
    today = datetime.now().strftime("%Y-%m-%d")
    return (
        f"---\ntitle: {topic}\ndate: {today}\nstatus: draft\n---\n\n"
        f"# {topic}\n\n{body}\n\n"
        f"（配图位：封面图 1 张，接素材库或文生图后替换）\n\n"
        f"---\n*本文由 AI 辅助生成*\n"
    )


# ── ⑥ 存草稿：自增编号，不覆盖旧稿 ────────────────────────────────────

def save_draft(content: str) -> Path:
    """编号取「草稿箱 + 已发布」两边的最大号 +1，避免发布挪走文件后编号回退覆盖旧稿。"""
    DRAFTS.mkdir(parents=True, exist_ok=True)
    used = [int(m.group(1)) for d in (DRAFTS, PUBLISHED) if d.exists()
            for p in d.glob("draft-*.md") if (m := re.match(r"draft-(\d+)\.md$", p.name))]
    path = DRAFTS / f"draft-{max(used, default=0) + 1:03d}.md"
    path.write_text(content, encoding="utf-8")
    return path


# ── ⑦ 人工审核闸：发布 = 外向不可逆 = 总是审批 ─────────────────────────

def review_gate(path: Path, content: str) -> bool:
    """摆出草稿给人看，等一个明确的 y；其它一切（n、回车、EOF）都是「不发」。"""
    print("\n—— 草稿预览（前 8 行）——")
    for line in content.splitlines()[:8]:
        print(f"  │ {line}")
    print(f"  └ 全文：{path}")
    try:
        ans = input("[人工审核] 确认发布这篇草稿吗？[y/N] ").strip().lower()
    except EOFError:
        print("[hold] 无人值守（EOF）→ fail-closed：不发布，草稿保留待人工处理")
        return False
    return ans == "y"


# ── ⑧ 发布：过了闸才走到这一步，发了就记台账 ──────────────────────────

def publish(path: Path) -> None:
    """样板的「发布」= 挪进 已发布/ 目录 + 台账记一笔（外向动作必须留账）。"""
    PUBLISHED.mkdir(parents=True, exist_ok=True)
    target = PUBLISHED / path.name
    shutil.move(path, target)
    with LEDGER.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"time": datetime.now().isoformat(timespec="seconds"),
                            "file": target.name}, ensure_ascii=False) + "\n")
    print(f"[publish] 已发布：{target}（台账 +1：{LEDGER.name}）")


# ── 主流程 ────────────────────────────────────────────────────────────

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="W16 案例二：个人内容生产流水线")
    parser.add_argument("--demo", action="store_true", help="全流水线走一遍（默认 FakeLLM）")
    parser.add_argument("--feed", help="真 RSS/Atom 源地址（仅支持 http/https）")
    parser.add_argument("--topic", help="直接指定选题，跳过采集打分")
    parser.add_argument("--real", action="store_true", help="起草用 DeepSeek（默认 deepseek-flash）")
    parser.add_argument("--reset", action="store_true", help="清空 demo 工作目录重来")
    args = parser.parse_args(argv)

    if args.reset and WORK.exists():
        shutil.rmtree(WORK)
        print(f"[reset] 已清空 {WORK}")
    if not args.demo:
        print("[skip] 跑 --demo 看「流水线 + 发布过人工闸」的完整实现。")
        return 0
    if args.real and not os.environ.get("DEEPSEEK_API_KEY"):
        print("[error] --real 需要 DEEPSEEK_API_KEY（不设 key 用默认 FakeLLM 即可零 API 跑通）")
        return 2

    if args.topic:
        topic = args.topic
        print(f"[pick] 选题（指定）：{topic}")
    else:
        candidates = SAMPLE_CANDIDATES
        if args.feed:
            try:
                candidates = fetch_feed(args.feed) or candidates
                print(f"[fetch] 从 {args.feed} 取到 {len(candidates)} 条候选")
            except Exception as exc:  # noqa: BLE001 —— 采集失败退内置样例，流水线不断
                print(f"[warn] 拉取 RSS 失败（{exc}），退回内置样例候选")
        topic = pick_topic(candidates)

    print(f"[draft] 起草（{'DeepSeek' if args.real else 'FakeLLM 模板，故意带 AI 味'}）")
    body = draft_real(topic) if args.real else draft_fake(topic)
    body = de_ai_polish(body)
    path = save_draft(layout(topic, body))
    print(f"[ok] 已存草稿：{path}")

    if review_gate(path, path.read_text(encoding="utf-8")):
        publish(path)
    else:
        print("[hold] 未发布，草稿保留——拒绝也是合法结果，Agent 不越权硬发")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
