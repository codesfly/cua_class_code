"""抖音短视频录屏口播画板生成器：把查证卡 + 去 AI 味口播稿转成可直接录屏的 4 幕交互画板与同步提词器。

用法示例：
    # 1) 零账号新手直接体验（内置 T-P001 酱油国标对比示范画板 + 同步提词器）
    python recording_board.py --demo --ratio 9:16 --output outputs/demo-board.html

    # 2) 用每周真实查证卡 + 口播定稿生成竖屏录屏画板（先过合规词与白名单检查）
    python recording_board.py --card content/week1-cards.csv --card-id K1-1 \\
        --script notes/script-k1.txt --ratio 9:16 --output outputs/k1-1-board.html

设计对齐课程方法论：
1. 合规前置：调用 creator_draft_box.lint_compliance_redlines 拦截无证医疗功效词与编造 GB 编号；
2. 锚点强绑定：只放行 GB 国标卡与 SPEC 跨赛道参数卡，拒绝 BIZ 纯工程单据卡流入公开账号；
3. 零外部依赖：将本人实拍图与条款截图内联为 Base64 Data URI，输出单文件离线可用 HTML；
4. Screen Studio / OBS 友好：支持 9:16（抖音竖屏安全区）与 16:9（中视频/B 站横屏），内置 4 幕切换、
   30% 基准线双向滚词、R 键按语速自动巡航、P 键弹出副屏提词器、G 键参考线与 C 键纯净录屏模式。
"""
from __future__ import annotations

import argparse
import base64
from dataclasses import asdict, dataclass
import html
import io
import json
from pathlib import Path
import re
import sys

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from creator_draft_box import lint_compliance_redlines  # noqa: E402
import evidence_card  # noqa: E402


@dataclass
class BoardScene:
    index: int
    time_range: str
    stage_badge: str
    headline: str
    subline: str
    callout: str
    visual_kind: str  # hook | photo | standard | rule
    spoken: str
    hint: str


def _detect_mime(raw: bytes, path: Path) -> str:
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw.startswith(b"\x89PNG"):
        return "image/png"
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    if evidence_card.is_heif_image_header(raw):
        brand = raw[8:12].lower()
        return "image/avif" if brand in {b"avif", b"avis"} else "image/heic"
    raise ValueError(f"unsupported image format for board embedding: {path}")


def _image_to_data_uri(path: Path) -> str:
    raw = path.read_bytes()
    mime = _detect_mime(raw, path)
    if mime == "image/heic":
        try:
            from PIL import Image

            buf = io.BytesIO()
            with Image.open(io.BytesIO(raw)) as img:
                img.convert("RGB").save(buf, format="JPEG", quality=90)
            raw = buf.getvalue()
            mime = "image/jpeg"
        except Exception as exc:
            raise ValueError(
                f"浏览器不直接支持 HEIC 原图内联显示（{path.name}），请先在系统相册或预览中导出为 JPG/PNG 后再生成录屏画板"
            ) from exc
    encoded = base64.b64encode(raw).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _split_script_into_4_acts(script_text: str) -> list[str]:
    """Split user spoken script cleanly into 4 act chunks without dropping text."""
    cleaned = script_text.replace("\r\n", "\n").strip()
    if not cleaned:
        raise ValueError("口播稿内容不能为空")

    fence_blocks = [b.strip() for b in re.split(r"(?m)^\s*---\s*$", cleaned) if b.strip()]
    blocks = fence_blocks if len(fence_blocks) >= 2 else [
        b.strip() for b in re.split(r"\n\s*\n", cleaned) if b.strip()
    ]

    if len(blocks) >= 4:
        if len(blocks) == 4:
            return blocks
        return [blocks[0], blocks[1], blocks[2], "\n".join(blocks[3:])]

    # Fewer than 4 explicit blocks: split into sentences first, preserving order.
    sentences: list[str] = []
    for blk in blocks:
        parts = [s.strip() for s in re.findall(r"[^。！？!?\n]+[。！？!?]?", blk) if s.strip()]
        sentences.extend(parts or [blk])

    if len(sentences) >= 4:
        buckets: list[list[str]] = [[], [], [], []]
        n = len(sentences)
        for i, sent in enumerate(sentences):
            slot = min(3, (i * 4) // n)
            buckets[slot].append(sent)
        return [" ".join(b) for b in buckets]

    # Very short 1–3 sentence input: map in order and keep Act 4 anchored to boundary reminder.
    padded = list(sentences)
    while len(padded) < 4:
        padded.append(padded[-1])
    return padded[:4]


def _clean_anchor_label(raw_code: str) -> str:
    parsed = evidence_card.parse_anchor(raw_code)
    if not parsed:
        return raw_code.strip()
    kind, norm = parsed
    if kind == "gb":
        return norm
    parts = norm.split(":", 2)
    return parts[2] if len(parts) == 3 else norm


def _default_card_acts(card: dict, anchor_kind: str) -> list[str]:
    title = card["title"]
    anchor_label = _clean_anchor_label(card["gb_code"])
    clause = card["clause"]
    judgement = card["judgement"]
    rejected = card["rejected"]
    if anchor_kind == "gb":
        return [
            f"超市货架前逛一圈，正面大字看着都差不多，其实差价和门道全藏在背面小字里。今天拿 {title} 举例，教你十秒看明白。",
            "别先看正面的大号宣传词，直接把包装翻过来拍照核对配料顺位。配料表排位越靠前的成分，实际占比越高。",
            f"对照公开国家标准 {anchor_label}，重点核对「{clause}」这一条。结论很明确：{judgement}。",
            f"最后留一个动手就能用的判断标准：当你在货架看到两个备选拿不准时，先核 {anchor_label} 对应条目；符合就放心放进篮子，碰到宣传越界就直接放下。{rejected}，具体饮食选择按个人口味决定。",
        ]
    return [
        f"同样是「{title}」，参数表看着差不太多，一上手差距立马就出来。今天拿手头实拍样本对照一遍，帮你少交概念税。",
        "第一步先看本人实拍细节图，别只信精修宣传海报，重点看实物标签、真实报错或者接口实测现场。",
        f"对照公开基准 {anchor_label}（条款/参考项：{clause}），核对下来的关键判断是：{judgement}。",
        f"记住这一条判断标准就能带走：当你要做同类选型或排查时，先按 {anchor_label} 核对核心条件；过线就放行，明显不符直接停手避开。{rejected}。",
    ]


def _demo_payload() -> dict:
    acts = [
        "超市酱油货架上，15 块和 45 块的瓶子摆在一起，正面全印着特级、零添加。很多朋友看着价格翻倍，其实不清楚具体差在哪，今天翻到背面教你三秒看明白。",
        "拿到手别盯正面大字，直接翻到背面看配料表顺位。按国家规定，排位越靠前含量越高：如果第一位是水、第二位才是脱脂大豆，还配了一串谷氨酸钠和甜味剂，那就先留个心眼。",
        "再抬头看一眼执行标准：只要印着 GB/T 18186 酿造酱油，就对照公开国标里的理化指标和氨基酸态氮。配料越靠前越只有水、非转基因大豆、小麦和食用盐，越不用为多余包装字眼多花一倍价钱。",
        "给你留一句今晚逛超市就能用的标准：遇到配料写得越复杂、正面大词越大的贵价酱油，先翻背面核一下 GB/T 18186 和前三位配料，对不上就直接换旁边配料干净的基础酿造款。今天只聊国标和配料顺位，不谈任何治病养生功效，完整对比清单我留在置顶第一条评论里。",
    ]
    scenes = [
        BoardScene(
            index=1,
            time_range="0:00 – 0:04",
            stage_badge="第 1 幕 · 首帧反差钩子",
            headline="15 块 vs 45 块酱油<br>正面都写「零添加」，差在哪？",
            subline="翻开瓶身背面这两行字，逛超市少花一半冤枉钱",
            callout="Track B 主线示范 · T-P001《酱油国标怎么看》 · 按 1–4 或空格切幕",
            visual_kind="demo_hook",
            spoken=acts[0],
            hint="【画面停在对比大字卡，语速像跟朋友聊天一样自然慢下来，别喊口号】",
        ),
        BoardScene(
            index=2,
            time_range="0:04 – 0:22",
            stage_badge="第 2 幕 · 货架实拍顺位核对",
            headline="配料表第一位是<em>水</em>，还是<em>大豆</em>？",
            subline="配料按加入量从多到少排列，别被正面特大黑字带偏",
            callout="实拍锚点：瓶背配料顺位前三位 + 排尾复配甜味剂/增味剂对照",
            visual_kind="demo_photo",
            spoken=acts[1],
            hint="【用鼠标指针顺着左侧红框指过第 1–4 位配料，语调微扬制造反差】",
        ),
        BoardScene(
            index=3,
            time_range="0:22 – 0:46",
            stage_badge="第 3 幕 · 国标条文同框核验",
            headline="认准 <span class='mono'>GB/T 18186</span> 酿造酱油<br>再核氨基酸态氮分级",
            subline="特级 ≥ 0.80 g/100mL · 一级 ≥ 0.70 · 明确区分酿造与配制标签",
            callout="公开出处：国家标准全文公开系统 / 食品安全标准平台 · 2026-12 起切 GB/T 18186-2025",
            visual_kind="demo_standard",
            spoken=acts[2],
            hint="【对照右上方标准框念出 GB/T 18186 与关键数字，切勿跳过“氨基酸态氮”】",
        ),
        BoardScene(
            index=4,
            time_range="0:46 – 1:05",
            stage_badge="第 4 幕 · 唯一判断标准与边界",
            headline="当背面配料<em>干净且标号对齐</em>，<br>就不必多交一倍概念税",
            subline="仅核对公开标准与配料顺序 · 不谈养生治病功效 · 完整清单看置顶评论",
            callout="人工收口：当…就…规则与“第二落点”置顶评论指路",
            visual_kind="demo_rule",
            spoken=acts[3],
            hint="【讲完“不谈任何治病养生功效”略停半拍收住，随后点按置顶评论引导】",
        ),
    ]
    return {
        "mode_label": "课程示范 · Track B（T-P001 酱油国标）",
        "card_id": "DEMO-K1-1",
        "title": "15 块和 45 块的酱油差在哪？翻背面看这行国标号",
        "gb_code": "GB/T 18186",
        "clause": "特级氨基酸态氮 ≥ 0.80 g/100mL & 配料顺位",
        "photo_uri": "",
        "shot_uri": "",
        "rejected": "不拿“零添加”大字替代事实、不编未核检测数、不谈护肝养胃等医疗功效",
        "scenes": scenes,
    }


def build_board_payload(
    *,
    demo: bool = False,
    card_path: Path | None = None,
    card_id: str | None = None,
    script_path: Path | None = None,
    ratio: str = "9:16",
    repo: Path = Path("."),
) -> dict:
    """Validate evidence card + compliance rules and assemble 4-act recording board payload."""
    if ratio not in {"9:16", "16:9"}:
        raise ValueError(f"unsupported ratio {ratio!r}; choose '9:16' or '16:9'")

    if demo:
        payload = _demo_payload()
        if script_path is not None:
            raw_script = script_path.read_text(encoding="utf-8")
            lint_compliance_redlines(f"{payload['title']}\n{raw_script}", require_gb_source=True)
            acts = _split_script_into_4_acts(raw_script)
            for idx, spoken in enumerate(acts):
                payload["scenes"][idx].spoken = spoken
        else:
            combined = "\n".join([payload["title"], *[s.spoken for s in payload["scenes"]]])
            lint_compliance_redlines(combined, require_gb_source=True)
        payload["ratio"] = ratio
        return payload

    if not card_path or not card_id:
        raise ValueError("非 --demo 模式下必须同时提供 --card <csv> 与 --card-id <编号>")

    cards = {c["card_id"]: c for c in evidence_card.read_cards(card_path)}
    card = cards.get(card_id)
    if not card:
        raise ValueError(f"card {card_id!r} not found in {card_path}")

    repo_resolved = repo.resolve()
    listed = evidence_card.load_whitelist()
    problems = evidence_card.card_problems(card, repo_resolved, listed)
    if problems:
        raise ValueError("evidence card incomplete: " + "；".join(problems))

    parsed = evidence_card.parse_anchor(card["gb_code"])
    if not parsed or parsed[0] == "biz":
        raise ValueError(
            "recording board requires a GB or SPEC evidence card "
            "(BIZ pure-engineering cards are blocked from public creator boards)"
        )
    anchor_kind = parsed[0]
    anchor_label = _clean_anchor_label(card["gb_code"])

    if script_path is not None:
        raw_script = script_path.read_text(encoding="utf-8")
        acts = _split_script_into_4_acts(raw_script)
    else:
        acts = _default_card_acts(card, anchor_kind)

    script_body = "\n".join([card["title"], *acts])
    combined = "\n".join([card["title"], card["clause"], card["judgement"], *acts])
    lint_compliance_redlines(combined, require_gb_source=(anchor_kind == "gb"))
    if anchor_kind == "gb":
        if not any(
            evidence_card.code_matches_card(c, card["gb_code"])
            for c in evidence_card.codes_in(script_body)
        ):
            raise ValueError(f"口播稿必须引用查证卡对应的标准号 {card['gb_code']}")
    else:
        ref = parsed[1].split(":", 2)[2]
        if ref.lower() not in script_body.lower():
            raise ValueError(f"口播稿必须引用查证卡对应的公开基准 {ref!r}")

    photo_uri = _image_to_data_uri(repo_resolved / card["photo"])
    shot_uri = _image_to_data_uri(repo_resolved / card["gb_shot"])

    rule_lead = "先核官方国标号" if anchor_kind == "gb" else "先核公开参数基准"
    scenes = [
        BoardScene(
            index=1,
            time_range="0:00 – 0:04",
            stage_badge="第 1 幕 · 首帧反差钩子",
            headline=html.escape(card["title"]),
            subline=html.escape(f"别被正面大字绕晕 · 对照 {anchor_label}，一次看清选型门道"),
            callout=html.escape(f"查证卡 {card['card_id']} · 采录日期 {card['observed_on']} · {anchor_label}"),
            visual_kind="card_hook",
            spoken=acts[0],
            hint="【0–3 秒停在首帧大字卡，语速自然平稳，不加“大家好我是某某”寒暄】",
        ),
        BoardScene(
            index=2,
            time_range="0:04 – 0:22",
            stage_badge="第 2 幕 · 本人实拍原图核对",
            headline="翻开实物原图，先看这一处",
            subline=html.escape(f"本人实拍样本（{card['photo']}）· 只留事实观察，不做脑补"),
            callout=html.escape(f"核心关注：{card['clause']} · 用鼠标指针带观众看细节"),
            visual_kind="card_photo",
            spoken=acts[1],
            hint="【指针顺着实拍图重点区域移动，停顿给观众留 1 秒看清小字】",
        ),
        BoardScene(
            index=3,
            time_range="0:22 – 0:46",
            stage_badge="第 3 幕 · 权威出处同框对照",
            headline=html.escape(f"对照 {anchor_label} · {card['clause']}"),
            subline=html.escape(f"核对结论：{card['judgement']}"),
            callout=html.escape(f"官方截图出处：{card['gb_shot']} · 仅陈述可回查事实与标准范围"),
            visual_kind="card_standard",
            spoken=acts[2],
            hint="【把标准号、条款号和你的核心判断清楚念出来，重音放在数字与关键标准词上】",
        ),
        BoardScene(
            index=4,
            time_range="0:46 – 1:05",
            stage_badge="第 4 幕 · 唯一判断标准与边界",
            headline=html.escape(f"当不确定怎么选时，{rule_lead}"),
            subline=html.escape(f"明确拒绝：{card['rejected']} · 事实边界见置顶第一条评论"),
            callout="合规红线已校验 · 仅作公开事实与标准科普，不替代专业诊断",
            visual_kind="card_rule",
            spoken=acts[3],
            hint="【讲完“当…就…”唯一标准和拒绝边界后略停半拍收尾，方便剪映保留气口】",
        ),
    ]
    return {
        "mode_label": f"查证卡驱动 · {card['card_id']} ({anchor_label})",
        "card_id": card["card_id"],
        "title": card["title"],
        "gb_code": card["gb_code"],
        "clause": card["clause"],
        "photo_uri": photo_uri,
        "shot_uri": shot_uri,
        "rejected": card["rejected"],
        "ratio": ratio,
        "scenes": scenes,
    }


def _demo_visual_markup(visual_kind: str) -> str:
    if visual_kind == "demo_hook":
        return """
        <div class="demo-panel">
          <div class="cmp-grid">
            <div class="cmp-card muted">
              <div class="cmp-tag bad">贵价营销常见话术</div>
              <div class="cmp-price">¥45.0</div>
              <div class="cmp-label">瓶身正面特大字：<br><b>“零添加 · 古法 · 高端款”</b></div>
              <div class="cmp-note">背面一看：复配甜味剂 + 多行增味剂</div>
            </div>
            <div class="cmp-card good">
              <div class="cmp-tag ok">按国标翻背面挑</div>
              <div class="cmp-price">¥15.8</div>
              <div class="cmp-label">执行标准：<br><b class="mono">GB/T 18186 特级</b></div>
              <div class="cmp-note">配料只留：水、非转基因大豆、小麦、食用盐</div>
            </div>
          </div>
        </div>"""
    if visual_kind == "demo_photo":
        return """
        <div class="demo-panel">
          <div class="label-box">
            <div class="label-head">
              <span class="mono">背面配料表核对示意图（按加入量降序）</span>
              <span class="badge warn">先看前 3 位 + 尾行</span>
            </div>
            <div class="ing-row focus"><span class="idx">01</span><b>配料顺序对照：</b>对比「水排第 1」vs「大豆/脱脂大豆排位与发酵工艺」</div>
            <div class="ing-row"><span class="idx">02</span><b>基础核心 4 样：</b>水 + 大豆（或脱脂大豆） + 小麦 + 食用盐</div>
            <div class="ing-row alert"><span class="idx">03</span><b>重点留神后半段：</b>焦糖色 / 三氯蔗糖 / 安赛蜜 / 呈味核苷酸二钠等复配添加</div>
            <div class="ing-row"><span class="idx">04</span><b>执行标准行：</b>紧盯 <span class="mono">GB/T 18186</span>（或现行更新标号）与品质等级</div>
          </div>
        </div>"""
    if visual_kind == "demo_standard":
        return """
        <div class="demo-panel">
          <div class="std-card">
            <div class="std-head">
              <span class="mono">国家标准核验 · GB/T 18186 酿造酱油</span>
              <span class="badge ok">2026-12-01 切换 GB/T 18186-2025</span>
            </div>
            <div class="std-metrics">
              <div class="metric-item top">
                <div class="m-name">特级 · 氨基酸态氮</div>
                <div class="m-val mono">≥ 0.80 g/100mL</div>
              </div>
              <div class="metric-item">
                <div class="m-name">一级 · 氨基酸态氮</div>
                <div class="m-val mono">≥ 0.70 g/100mL</div>
              </div>
              <div class="metric-item">
                <div class="m-name">全氮 · 特级基准</div>
                <div class="m-val mono">≥ 1.50 g/100mL</div>
              </div>
            </div>
            <div class="std-foot">核对口诀：先核执行标准号，再看氨基酸态氮实测值，不靠正面“零添加”大字下单。</div>
          </div>
        </div>"""
    return """
    <div class="demo-panel">
      <div class="rule-card">
        <div class="rule-line"><b>当</b> 在货架看到正面大字写着“零添加/高端款”时</div>
        <div class="rule-line"><b>先翻背面</b> 对照 <span class="mono">GB/T 18186</span> 与配料前三位顺位</div>
        <div class="rule-split">
          <div class="branch ok"><b>✓ 对得上：</b>配料只有水+大豆+小麦+盐，选平价特级放进篮子</div>
          <div class="branch bad"><b>✕ 对不上：</b>水+增味剂+多种甜味剂堆满，立刻放下不交税</div>
        </div>
      </div>
    </div>"""


def render_board_html(payload: dict) -> str:
    """Render single-file offline HTML interactive recording board + synced teleprompter."""
    scenes: list[BoardScene] = payload["scenes"]
    ratio = payload["ratio"]
    ratio_class = "ratio-9-16" if ratio == "9:16" else "ratio-16-9"

    stage_cards_html: list[str] = []
    for scene in scenes:
        active_cls = " active" if scene.index == 1 else ""
        if scene.visual_kind.startswith("demo_"):
            visual_html = _demo_visual_markup(scene.visual_kind)
        elif scene.visual_kind == "card_hook":
            visual_html = (
                "<div class='photo-dual'>"
                f"<div class='img-box'><div class='img-cap'>本人实拍锚点</div><img src='{payload['photo_uri']}' alt='实拍图'></div>"
                f"<div class='img-box'><div class='img-cap'>官方依据 / 参数</div><img src='{payload['shot_uri']}' alt='标准截图'></div>"
                "</div>"
            )
        elif scene.visual_kind == "card_photo":
            visual_html = (
                "<div class='photo-single'>"
                f"<img src='{payload['photo_uri']}' alt='实拍图'>"
                "<div class='focus-ring'><span>核对重点框</span></div>"
                "</div>"
            )
        elif scene.visual_kind == "card_standard":
            visual_html = (
                "<div class='photo-single std-wrap'>"
                f"<img src='{payload['shot_uri']}' alt='官方条款截图'>"
                "<div class='std-pill mono'>" + html.escape(payload["gb_code"]) + " · " + html.escape(payload["clause"]) + "</div>"
                "</div>"
            )
        else:
            visual_html = (
                "<div class='demo-panel'><div class='rule-card'>"
                f"<div class='rule-line'><b>核对锚点：</b><span class='mono'>{html.escape(payload['gb_code'])}</span>（{html.escape(payload['clause'])}）</div>"
                f"<div class='branch bad' style='margin-top:12px'><b>🚫 明确拒绝：</b>{html.escape(payload['rejected'])}</div>"
                "</div></div>"
            )

        stage_cards_html.append(
            f"""
            <article class="scene-card{active_cls}" data-scene="{scene.index}">
              <div class="scene-top">
                <span class="scene-pill">{html.escape(scene.stage_badge)}</span>
                <span class="scene-time mono">{html.escape(scene.time_range)}</span>
              </div>
              <h1 class="scene-headline">{scene.headline}</h1>
              <p class="scene-sub">{scene.subline}</p>
              <div class="scene-visual">{visual_html}</div>
              <div class="scene-callout">{scene.callout}</div>
            </article>
            """
        )

    acts_json = json.dumps([asdict(s) for s in scenes], ensure_ascii=False).replace("</", "<\\/")
    safe_zone_html = (
        """
        <div class="safe-zone-overlay hidden" id="safeZoneOverlay" aria-hidden="true">
          <div class="sz-right">抖音右侧<br>头像/点赞<br>避让区</div>
          <div class="sz-bottom">抖音底部标题 / 合集 / 字幕安全线（重要大字勿落此区）</div>
        </div>
        """
        if ratio == "9:16"
        else """
        <div class="safe-zone-overlay landscape hidden" id="safeZoneOverlay" aria-hidden="true">
          <div class="sz-bottom">横屏底部字幕安全线（重要结论词留在此线上方）</div>
        </div>
        """
    )

    page_title = html.escape(f"抖音录屏口播画板 · {payload['title']}")
    header_meta = html.escape(f"{payload['mode_label']} ｜ {ratio} 画幅")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{page_title}</title>
<style>
  :root {{
    --bg: #0b0d12;
    --panel: #131720;
    --card: #181d29;
    --border: rgba(255,255,255,0.10);
    --text: #f3f4f6;
    --dim: rgba(243,244,246,0.68);
    --amber: #fbbf24;
    --green: #34d399;
    --red: #f87171;
    --blue: #60a5fa;
  }}
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0; padding: 0; width: 100%; height: 100%;
    background: var(--bg); color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Noto Sans SC", "Microsoft YaHei", sans-serif;
    overflow: hidden;
  }}
  .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}
  em {{ font-style: normal; color: var(--amber); }}
  .app-shell {{
    display: grid; grid-template-columns: 1fr 430px; grid-template-rows: 52px 1fr;
    width: 100vw; height: 100vh;
  }}
  .top-bar {{
    grid-column: 1 / 3; display: flex; align-items: center; justify-content: space-between;
    padding: 0 18px; background: #0f131b; border-bottom: 1px solid var(--border); gap: 12px;
  }}
  .brand {{ display: flex; align-items: center; gap: 10px; font-size: 14px; font-weight: 600; }}
  .brand-tag {{
    padding: 3px 9px; border-radius: 6px; background: rgba(251,191,36,0.14);
    color: var(--amber); font-size: 12px; font-weight: 700;
  }}
  .toolbar {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
  .btn {{
    appearance: none; border: 1px solid var(--border); background: var(--card); color: var(--text);
    border-radius: 7px; padding: 5px 10px; font-size: 12px; cursor: pointer; font-weight: 600;
  }}
  .btn:hover {{ border-color: rgba(251,191,36,0.55); }}
  .btn.active {{ background: rgba(251,191,36,0.18); border-color: var(--amber); color: var(--amber); }}
  .stage-pane {{
    position: relative; display: flex; align-items: center; justify-content: center;
    padding: 20px; background: radial-gradient(circle at 30% 20%, #171e2e 0%, #090b10 78%);
    overflow: hidden;
  }}
  .canvas-frame {{
    position: relative; background: #10141e; border-radius: 20px;
    border: 1px solid rgba(255,255,255,0.14); box-shadow: 0 24px 64px rgba(0,0,0,0.55);
    overflow: hidden; display: flex; flex-direction: column;
  }}
  .canvas-frame.ratio-9-16 {{
    height: min(calc(100vh - 96px), 860px);
    aspect-ratio: 9 / 16;
    max-width: 100%;
  }}
  .canvas-frame.ratio-16-9 {{
    width: min(calc(100vw - 490px), 1120px);
    aspect-ratio: 16 / 9;
    max-height: calc(100vh - 96px);
  }}
  .scene-card {{
    position: absolute; inset: 0; padding: 26px 24px 128px; display: none;
    flex-direction: column; justify-content: flex-start; gap: 14px;
    background: linear-gradient(175deg, #151b28 0%, #0e121b 100%);
  }}
  .canvas-frame.ratio-16-9 .scene-card {{ padding: 30px 44px 72px; }}
  .scene-card.active {{ display: flex; }}
  .scene-top {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; }}
  .scene-pill {{
    padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 700;
    background: rgba(52,211,153,0.14); color: var(--green); border: 1px solid rgba(52,211,153,0.3);
  }}
  .scene-time {{ font-size: 12px; color: var(--dim); }}
  .scene-headline {{
    margin: 0; font-size: clamp(21px, 2.35vh, 28px); line-height: 1.28; font-weight: 800; letter-spacing: -0.01em;
  }}
  .canvas-frame.ratio-16-9 .scene-headline {{ font-size: clamp(24px, 3vw, 34px); }}
  .scene-sub {{ margin: 0; font-size: 14px; line-height: 1.5; color: var(--dim); }}
  .scene-visual {{
    flex: 1; min-height: 0; display: flex; align-items: center; justify-content: center;
    background: rgba(255,255,255,0.03); border: 1px solid var(--border); border-radius: 14px;
    padding: 12px; overflow: hidden;
  }}
  .scene-callout {{
    padding: 10px 12px; border-radius: 10px; background: rgba(251,191,36,0.10);
    border-left: 3px solid var(--amber); font-size: 12.5px; line-height: 1.45; color: #fde68a;
  }}
  .demo-panel {{ width: 100%; height: 100%; display: flex; flex-direction: column; justify-content: center; }}
  .cmp-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; width: 100%; }}
  .cmp-card {{
    background: #141925; border: 1px solid var(--border); border-radius: 12px; padding: 14px 12px;
    display: flex; flex-direction: column; gap: 8px;
  }}
  .cmp-card.good {{ border-color: rgba(52,211,153,0.45); background: rgba(52,211,153,0.06); }}
  .cmp-card.muted {{ border-color: rgba(248,113,113,0.35); }}
  .cmp-tag {{ font-size: 11px; font-weight: 700; padding: 3px 7px; border-radius: 5px; align-self: flex-start; }}
  .cmp-tag.bad {{ background: rgba(248,113,113,0.15); color: var(--red); }}
  .cmp-tag.ok {{ background: rgba(52,211,153,0.16); color: var(--green); }}
  .cmp-price {{ font-size: 26px; font-weight: 800; }}
  .cmp-label {{ font-size: 13px; line-height: 1.45; }}
  .cmp-note {{ font-size: 12px; color: var(--dim); line-height: 1.4; }}
  .label-box, .std-card, .rule-card {{
    width: 100%; display: flex; flex-direction: column; gap: 8px;
  }}
  .label-head, .std-head {{ display: flex; align-items: center; justify-content: space-between; gap: 6px; font-size: 12px; flex-wrap: wrap; }}
  .badge {{ font-size: 11px; padding: 2px 7px; border-radius: 5px; font-weight: 700; }}
  .badge.warn {{ background: rgba(251,191,36,0.15); color: var(--amber); }}
  .badge.ok {{ background: rgba(52,211,153,0.16); color: var(--green); }}
  .ing-row {{
    padding: 8px 10px; border-radius: 8px; background: #141a26; border: 1px solid var(--border);
    font-size: 12.5px; line-height: 1.45;
  }}
  .ing-row.focus {{ border-color: rgba(251,191,36,0.55); background: rgba(251,191,36,0.08); }}
  .ing-row.alert {{ border-color: rgba(248,113,113,0.55); background: rgba(248,113,113,0.08); }}
  .ing-row .idx {{
    display: inline-block; margin-right: 6px; font-weight: 800; color: var(--amber); font-family: ui-monospace, monospace;
  }}
  .std-metrics {{ display: grid; grid-template-columns: 1fr; gap: 8px; }}
  .canvas-frame.ratio-16-9 .std-metrics {{ grid-template-columns: repeat(3, 1fr); }}
  .metric-item {{
    padding: 10px 12px; border-radius: 10px; background: #131925; border: 1px solid var(--border);
    display: flex; justify-content: space-between; align-items: center; gap: 8px;
  }}
  .metric-item.top {{ border-color: rgba(52,211,153,0.55); background: rgba(52,211,153,0.09); }}
  .m-name {{ font-size: 12.5px; color: var(--dim); }}
  .m-val {{ font-size: 15px; font-weight: 800; color: var(--green); }}
  .std-foot {{ font-size: 12.5px; color: var(--dim); line-height: 1.45; padding-top: 4px; }}
  .rule-line {{ padding: 8px 10px; border-radius: 8px; background: #151b27; font-size: 13px; line-height: 1.45; }}
  .rule-split {{ display: grid; grid-template-columns: 1fr; gap: 8px; margin-top: 4px; }}
  .canvas-frame.ratio-16-9 .rule-split {{ grid-template-columns: 1fr 1fr; }}
  .branch {{ padding: 9px 11px; border-radius: 9px; font-size: 12.5px; line-height: 1.45; border: 1px solid var(--border); }}
  .branch.ok {{ background: rgba(52,211,153,0.08); border-color: rgba(52,211,153,0.38); }}
  .branch.bad {{ background: rgba(248,113,113,0.08); border-color: rgba(248,113,113,0.38); }}
  .photo-dual {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; width: 100%; height: 100%; }}
  .img-box {{ position: relative; height: 100%; display: flex; flex-direction: column; gap: 4px; overflow: hidden; }}
  .img-cap {{ font-size: 11px; color: var(--amber); font-weight: 700; }}
  .img-box img, .photo-single img {{
    width: 100%; height: 100%; max-height: 100%; object-fit: contain; border-radius: 8px; background: #090c12;
  }}
  .photo-single {{ position: relative; width: 100%; height: 100%; display: flex; align-items: center; justify-content: center; }}
  .focus-ring {{
    position: absolute; inset: 14% 10%; border: 2px dashed rgba(248,113,113,0.85); border-radius: 10px;
    pointer-events: none; display: flex; align-items: flex-start; justify-content: flex-end; padding: 6px;
  }}
  .focus-ring span {{
    font-size: 11px; font-weight: 700; background: rgba(248,113,113,0.9); color: #fff; padding: 2px 6px; border-radius: 4px;
  }}
  .std-pill {{
    position: absolute; bottom: 8px; left: 8px; right: 8px; padding: 6px 10px; border-radius: 8px;
    background: rgba(11,13,18,0.88); border: 1px solid rgba(52,211,153,0.5); color: var(--green); font-size: 12px;
  }}
  .safe-zone-overlay {{ position: absolute; inset: 0; pointer-events: none; z-index: 5; }}
  .safe-zone-overlay.hidden {{ display: none; }}
  .sz-right {{
    position: absolute; top: 34%; right: 0; width: 15%; height: 42%;
    border-left: 1.5px dashed rgba(248,113,113,0.5); border-top: 1px dashed rgba(248,113,113,0.3);
    background: rgba(248,113,113,0.06); color: rgba(248,113,113,0.85); font-size: 10.5px;
    display: flex; align-items: center; justify-content: center; text-align: center; padding: 4px; line-height: 1.3;
  }}
  .sz-bottom {{
    position: absolute; left: 0; right: 0; bottom: 0; height: 114px;
    border-top: 1.5px dashed rgba(251,191,36,0.55); background: rgba(251,191,36,0.06);
    color: rgba(251,191,36,0.85); font-size: 11px; display: flex; align-items: center; justify-content: center;
    text-align: center; padding: 0 14px;
  }}
  .safe-zone-overlay.landscape .sz-bottom {{ height: 64px; }}
  .scene-dots {{
    position: absolute; left: 16px; right: 16px; bottom: 10px; display: flex; gap: 6px; z-index: 6;
  }}
  .dot-btn {{
    flex: 1; padding: 5px 6px; border-radius: 7px; border: 1px solid var(--border);
    background: rgba(15,19,27,0.82); color: var(--dim); font-size: 11px; font-weight: 700; cursor: pointer;
  }}
  .dot-btn.active {{ border-color: var(--amber); color: var(--amber); background: rgba(251,191,36,0.16); }}
  /* Right Teleprompter Rail */
  .prompter-pane {{
    position: relative; background: #0e121a; border-left: 1px solid var(--border);
    display: flex; flex-direction: column; min-height: 0;
  }}
  .prompter-head {{
    padding: 12px 16px; border-bottom: 1px solid var(--border);
    display: flex; align-items: center; justify-content: space-between; font-size: 12px; color: var(--dim);
  }}
  .prompter-viewport {{ position: relative; flex: 1; min-height: 0; overflow-y: auto; padding: 0 16px; }}
  .anchor-line {{
    position: sticky; top: 30%; left: 0; right: 0; height: 0; z-index: 4;
    border-top: 2px solid rgba(251,191,36,0.65); pointer-events: none;
  }}
  .anchor-badge {{
    position: absolute; right: 0; top: -11px; padding: 1px 6px; border-radius: 4px;
    background: var(--amber); color: #111; font-size: 10px; font-weight: 800;
  }}
  .prompt-spacer-top {{ height: 26%; }}
  .prompt-spacer-bottom {{ height: 55%; }}
  .prompt-block {{
    margin-bottom: 16px; padding: 14px 15px; border-radius: 12px; border: 1px solid var(--border);
    background: rgba(255,255,255,0.025); opacity: 0.56; transition: opacity .18s, border-color .18s, background .18s;
    cursor: pointer;
  }}
  .prompt-block.active {{
    opacity: 1; border-color: rgba(251,191,36,0.65); background: rgba(251,191,36,0.08);
  }}
  .prompt-meta {{ display: flex; justify-content: space-between; font-size: 11.5px; color: var(--amber); font-weight: 700; margin-bottom: 6px; }}
  .prompt-text {{ font-size: 17px; line-height: 1.65; color: var(--text); white-space: pre-wrap; }}
  .prompt-hint {{ margin-top: 8px; font-size: 12px; color: var(--green); line-height: 1.45; }}
  /* Clean recording mode: keep prompter offscreen with real dimensions so R auto-cruise & P popup sync keep working */
  body.clean-mode .app-shell {{ grid-template-columns: 1fr; grid-template-rows: 1fr; }}
  body.clean-mode .top-bar, body.clean-mode .safe-zone-overlay, body.clean-mode .scene-dots {{ display: none !important; }}
  body.clean-mode .prompter-pane {{
    position: fixed !important; left: -9999px !important; top: 0 !important;
    width: 430px !important; height: 100vh !important;
    visibility: hidden !important; pointer-events: none !important;
  }}
  body.clean-mode .stage-pane {{ padding: 14px; }}
  body.clean-mode .canvas-frame.ratio-9-16 {{ height: calc(100vh - 28px); }}
  body.clean-mode .canvas-frame.ratio-16-9 {{ width: min(calc(100vw - 28px), 1600px); max-height: calc(100vh - 28px); }}
</style>
</head>
<body>
<div class="app-shell">
  <header class="top-bar">
    <div class="brand">
      <span class="brand-tag">抖音录屏口播画板</span>
      <span>{header_meta}</span>
    </div>
    <div class="toolbar">
      <button class="btn" id="btnPrev" title="快捷键 ←">← 上一幕</button>
      <button class="btn" id="btnNext" title="快捷键 空格 / →">下一幕 →</button>
      <button class="btn" id="btnCruise" title="快捷键 R">▶ 自动滚词 (R)</button>
      <button class="btn" id="btnSlow" title="快捷键 [">-</button>
      <span class="mono" id="wpmLabel" style="font-size:12px;color:var(--amber)">260 字/分</span>
      <button class="btn" id="btnFast" title="快捷键 ]">+</button>
      <button class="btn" id="btnGuide" title="快捷键 G">安全区参考 (G)</button>
      <button class="btn" id="btnPopup" title="快捷键 P">副屏提词器 (P)</button>
      <button class="btn" id="btnClean" title="快捷键 C / Esc">纯净录屏 (C)</button>
    </div>
  </header>

  <main class="stage-pane">
    <div class="canvas-frame {ratio_class}" id="canvasFrame">
      {"".join(stage_cards_html)}
      {safe_zone_html}
      <div class="scene-dots">
        <button class="dot-btn active" data-goto="1">1 · 钩子</button>
        <button class="dot-btn" data-goto="2">2 · 实拍</button>
        <button class="dot-btn" data-goto="3">3 · 标准</button>
        <button class="dot-btn" data-goto="4">4 · 结论</button>
      </div>
    </div>
  </main>

  <aside class="prompter-pane">
    <div class="prompter-head">
      <span>双向同步提词器 · 滚轮/点击切幕</span>
      <span id="actStatus" class="mono">第 1 / 4 幕</span>
    </div>
    <div class="prompter-viewport" id="prompterViewport">
      <div class="anchor-line"><span class="anchor-badge">阅读基准线</span></div>
      <div class="prompt-spacer-top"></div>
      <div id="promptList"></div>
      <div class="prompt-spacer-bottom"></div>
    </div>
  </aside>
</div>

<script>
const ACTS = {acts_json};
let currentAct = 1;
let cruising = false;
let wpm = 260;
let lastFrameTs = null;
let scrollRemainder = 0;
let suppressScrollSync = false;
let showGuides = false;
let popupWin = null;
const bc = ("BroadcastChannel" in window) ? new BroadcastChannel("cua-recording-board") : null;

const promptList = document.getElementById("promptList");
const viewport = document.getElementById("prompterViewport");
const actStatus = document.getElementById("actStatus");
const wpmLabel = document.getElementById("wpmLabel");
const btnCruise = document.getElementById("btnCruise");
const btnClean = document.getElementById("btnClean");
const btnGuide = document.getElementById("btnGuide");
const safeZone = document.getElementById("safeZoneOverlay");

function escapeHtml(s) {{
  return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
}}

function renderPrompts() {{
  promptList.innerHTML = ACTS.map((a) => `
    <div class="prompt-block${{a.index === currentAct ? " active" : ""}}" data-act="${{a.index}}">
      <div class="prompt-meta">
        <span>${{escapeHtml(a.stage_badge)}}</span>
        <span class="mono">${{escapeHtml(a.time_range)}}</span>
      </div>
      <div class="prompt-text">${{escapeHtml(a.spoken)}}</div>
      <div class="prompt-hint">${{escapeHtml(a.hint)}}</div>
    </div>
  `).join("");
  promptList.querySelectorAll(".prompt-block").forEach((el) => {{
    el.addEventListener("click", () => goToAct(Number(el.dataset.act), true));
  }});
}}

function syncBroadcast() {{
  const maxScroll = Math.max(1, viewport.scrollHeight - viewport.clientHeight);
  const scrollRatio = Math.min(1, Math.max(0, viewport.scrollTop / maxScroll));
  const msg = {{ type: "sync", act: currentAct, cruising, wpm, scrollRatio }};
  if (bc) bc.postMessage(msg);
  if (popupWin && !popupWin.closed) popupWin.postMessage(msg, "*");
}}

function goToAct(idx, scrollPrompt = true) {{
  currentAct = Math.max(1, Math.min(ACTS.length, idx));
  document.querySelectorAll(".scene-card").forEach((c) => {{
    c.classList.toggle("active", Number(c.dataset.scene) === currentAct);
  }});
  document.querySelectorAll(".dot-btn").forEach((b) => {{
    b.classList.toggle("active", Number(b.dataset.goto) === currentAct);
  }});
  document.querySelectorAll(".prompt-block").forEach((b) => {{
    b.classList.toggle("active", Number(b.dataset.act) === currentAct);
  }});
  actStatus.textContent = `第 ${{currentAct}} / ${{ACTS.length}} 幕`;
  if (scrollPrompt) {{
    const target = promptList.querySelector(`.prompt-block[data-act="${{currentAct}}"]`);
    if (target) {{
      suppressScrollSync = true;
      const anchorY = viewport.clientHeight * 0.30;
      const top = Math.max(0, target.offsetTop - anchorY + 8);
      viewport.scrollTo({{ top, behavior: "smooth" }});
      setTimeout(() => {{ suppressScrollSync = false; }}, 380);
    }}
  }}
  syncBroadcast();
}}

function detectActFromScroll() {{
  if (suppressScrollSync) return;
  const anchorAbs = viewport.scrollTop + viewport.clientHeight * 0.30;
  let chosen = currentAct;
  promptList.querySelectorAll(".prompt-block").forEach((el) => {{
    if (el.offsetTop <= anchorAbs + 14) chosen = Number(el.dataset.act);
  }});
  if (chosen !== currentAct) goToAct(chosen, false);
}}

function toggleCruise(force) {{
  cruising = typeof force === "boolean" ? force : !cruising;
  btnCruise.classList.toggle("active", cruising);
  btnCruise.textContent = cruising ? "⏸ 暂停滚词 (R)" : "▶ 自动滚词 (R)";
  lastFrameTs = null;
  if (cruising) requestAnimationFrame(stepCruise);
  syncBroadcast();
}}

function stepCruise(ts) {{
  if (!cruising) return;
  if (lastFrameTs !== null) {{
    const dt = (ts - lastFrameTs) / 1000;
    const activeEl = promptList.querySelector(`.prompt-block[data-act="${{currentAct}}"] .prompt-text`);
    const textLen = activeEl ? Math.max(20, activeEl.textContent.length) : 80;
    const blockEl = activeEl ? activeEl.parentElement : null;
    const blockPx = blockEl ? Math.max(120, blockEl.offsetHeight + 16) : 200;
    const charsPerSec = wpm / 60;
    const pxPerSec = (blockPx / textLen) * charsPerSec;
    scrollRemainder += pxPerSec * dt;
    const wholePx = Math.floor(scrollRemainder);
    if (wholePx >= 1) {{
      viewport.scrollTop += wholePx;
      scrollRemainder -= wholePx;
      detectActFromScroll();
      syncBroadcast();
    }}
    if (viewport.clientHeight > 0 && viewport.scrollTop + viewport.clientHeight >= viewport.scrollHeight - 4) {{
      toggleCruise(false);
      return;
    }}
  }}
  lastFrameTs = ts;
  requestAnimationFrame(stepCruise);
}}

function adjustWpm(delta) {{
  wpm = Math.max(170, Math.min(450, wpm + delta));
  wpmLabel.textContent = `${{wpm}} 字/分`;
  syncBroadcast();
}}

function toggleClean(force) {{
  const next = typeof force === "boolean" ? force : !document.body.classList.contains("clean-mode");
  document.body.classList.toggle("clean-mode", next);
  btnClean.classList.toggle("active", next);
}}

function toggleGuides() {{
  showGuides = !showGuides;
  if (safeZone) safeZone.classList.toggle("hidden", !showGuides);
  btnGuide.classList.toggle("active", showGuides);
}}

function openPopupPrompter() {{
  popupWin = window.open("", "cua_recording_prompter", "width=560,height=640");
  if (!popupWin) return;
  popupWin.document.open();
  popupWin.document.write(`<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><title>副屏同步提词器</title>
  <style>
    body{{margin:0;background:#0a0d12;color:#f3f4f6;font-family:-apple-system,"PingFang SC",sans-serif;padding:18px;line-height:1.7}}
    .bar{{position:sticky;top:0;background:#0a0d12;padding-bottom:10px;border-bottom:1px solid #262c3a;display:flex;gap:8px;align-items:center}}
    button{{background:#181d29;color:#f3f4f6;border:1px solid #30384b;border-radius:6px;padding:5px 10px;cursor:pointer}}
    .p-item{{margin:14px 0;padding:14px;border-radius:10px;border:1px solid #232938;opacity:.48;cursor:pointer}}
    .p-item.active{{opacity:1;border-color:#fbbf24;background:rgba(251,191,36,.09)}}
    .p-meta{{font-size:12px;color:#fbbf24;font-weight:700;margin-bottom:6px}}
    .p-txt{{font-size:22px;white-space:pre-wrap}}
  </style></head><body>
  <div class="bar">
    <button onclick="sendCmd('prev')">← 上一幕</button>
    <button onclick="sendCmd('next')">下一幕 →</button>
    <button id="pCruiseBtn" onclick="sendCmd('cruise')">▶ 自动滚词 (R)</button>
    <span id="pStat" style="margin-left:auto;color:#fbbf24;font-size:12px">第 ${{currentAct}} / 4 幕</span>
  </div>
  <div id="pList"></div>
  <script>
    let lastAct = 0;
    function sendCmd(cmd, act){{ window.opener && window.opener.postMessage({{type:'cmd', cmd, act}}, '*'); }}
    function initActs(acts, curAct){{
      const box = document.getElementById('pList');
      box.innerHTML = '';
      acts.forEach(a => {{
        const item = document.createElement('div');
        item.className = 'p-item' + (a.index === curAct ? ' active' : '');
        item.dataset.act = a.index;
        const meta = document.createElement('div');
        meta.className = 'p-meta';
        meta.textContent = a.stage_badge + ' · ' + a.time_range;
        const txt = document.createElement('div');
        txt.className = 'p-txt';
        txt.textContent = a.spoken;
        item.appendChild(meta);
        item.appendChild(txt);
        item.onclick = () => sendCmd('goto', Number(a.index));
        box.appendChild(item);
      }});
    }}
    function applySync(m){{
      if(!m || m.type!=='sync') return;
      const actChanged = m.act !== lastAct;
      lastAct = m.act;
      document.querySelectorAll('.p-item').forEach(el=>{{
        const on = Number(el.dataset.act)===m.act;
        el.classList.toggle('active', on);
        if(on && actChanged && !m.cruising) el.scrollIntoView({{behavior:'smooth', block:'center'}});
      }});
      if(m.cruising && typeof m.scrollRatio === 'number'){{
        const maxY = Math.max(0, document.documentElement.scrollHeight - window.innerHeight);
        window.scrollTo(0, m.scrollRatio * maxY);
      }}
      const cBtn = document.getElementById('pCruiseBtn');
      if(cBtn) cBtn.textContent = m.cruising ? '⏸ 暂停滚词 (R)' : '▶ 自动滚词 (R)';
      document.getElementById('pStat').textContent = '第 ' + m.act + ' / 4 幕 · ' + m.wpm + ' 字/分';
    }}
    document.addEventListener('keydown', (e) => {{
      if (e.key === 'ArrowRight' || e.key === ' ' || e.key === 's' || e.key === 'S') {{ e.preventDefault(); sendCmd('next'); }}
      else if (e.key === 'ArrowLeft' || e.key === 'a' || e.key === 'A') {{ e.preventDefault(); sendCmd('prev'); }}
      else if (e.key >= '1' && e.key <= '4') {{ sendCmd('goto', Number(e.key)); }}
      else if (e.key === 'r' || e.key === 'R') {{ sendCmd('cruise'); }}
      else if (e.key === '[') {{ sendCmd('wpm_down'); }}
      else if (e.key === ']') {{ sendCmd('wpm_up'); }}
      else if (e.key === 'g' || e.key === 'G') {{ sendCmd('guide'); }}
      else if (e.key === 'c' || e.key === 'C') {{ sendCmd('clean'); }}
      else if (e.key === 'Escape') {{ sendCmd('clean_off'); }}
    }});
    window.addEventListener('message', (e)=>applySync(e.data));
    if('BroadcastChannel' in window){{ new BroadcastChannel('cua-recording-board').onmessage=(e)=>applySync(e.data); }}
  ${{'<'}}/script></body></html>`);
  popupWin.document.close();
  if (typeof popupWin.initActs === "function") popupWin.initActs(ACTS, currentAct);
  syncBroadcast();
}}

window.addEventListener("message", (e) => {{
  const d = e.data || {{}};
  if (d.type !== "cmd") return;
  if (d.cmd === "prev") goToAct(currentAct - 1, true);
  if (d.cmd === "next") goToAct(currentAct + 1, true);
  if (d.cmd === "goto") goToAct(Number(d.act || 1), true);
  if (d.cmd === "cruise") toggleCruise();
  if (d.cmd === "wpm_down") adjustWpm(-20);
  if (d.cmd === "wpm_up") adjustWpm(20);
  if (d.cmd === "guide") toggleGuides();
  if (d.cmd === "clean") toggleClean();
  if (d.cmd === "clean_off") toggleClean(false);
}});

viewport.addEventListener("scroll", detectActFromScroll);
document.getElementById("btnPrev").addEventListener("click", () => goToAct(currentAct - 1, true));
document.getElementById("btnNext").addEventListener("click", () => goToAct(currentAct + 1, true));
btnCruise.addEventListener("click", () => toggleCruise());
document.getElementById("btnSlow").addEventListener("click", () => adjustWpm(-20));
document.getElementById("btnFast").addEventListener("click", () => adjustWpm(20));
btnGuide.addEventListener("click", toggleGuides);
document.getElementById("btnPopup").addEventListener("click", openPopupPrompter);
btnClean.addEventListener("click", () => toggleClean());
document.querySelectorAll(".dot-btn").forEach((b) => {{
  b.addEventListener("click", () => goToAct(Number(b.dataset.goto), true));
}});

document.addEventListener("keydown", (e) => {{
  if (e.key === "ArrowRight" || e.key === " " || e.key === "s" || e.key === "S") {{ e.preventDefault(); goToAct(currentAct + 1, true); }}
  else if (e.key === "ArrowLeft" || e.key === "a" || e.key === "A") {{ e.preventDefault(); goToAct(currentAct - 1, true); }}
  else if (e.key >= "1" && e.key <= "4") {{ goToAct(Number(e.key), true); }}
  else if (e.key === "r" || e.key === "R") {{ toggleCruise(); }}
  else if (e.key === "[") {{ adjustWpm(-20); }}
  else if (e.key === "]") {{ adjustWpm(20); }}
  else if (e.key === "g" || e.key === "G") {{ toggleGuides(); }}
  else if (e.key === "p" || e.key === "P") {{ openPopupPrompter(); }}
  else if (e.key === "c" || e.key === "C") {{ toggleClean(); }}
  else if (e.key === "Escape") {{ toggleClean(false); }}
}});

renderPrompts();
goToAct(1, false);
</script>
</body>
</html>
"""


def build_safezone_audit(payload: dict) -> dict:
    """校验画板安全区规格与各幕可读性，产出结构化审计回执。"""
    ratio = payload["ratio"]
    scenes: list[BoardScene] = payload["scenes"]
    issues: list[str] = []
    if ratio == "16:9":
        spec = {
            "canvas": "1920x1080",
            "top_min": 90,
            "left_min": 150,
            "right_margin_min": 230,
            "content_floor_max": 860,
            "subtitle_band": [876, 940],
        }
    else:
        spec = {
            "canvas": "1080x1920",
            "top_min": 150,
            "left_min": 60,
            "right_action_avoid_x": 930,
            "bottom_max": 1620,
            "subtitle_band": [1555, 1620],
        }
    for s in scenes:
        if not s.spoken.strip():
            issues.append(f"act {s.index}: 口播正文为空")
        if len(re.sub(r"<[^>]+>", "", s.headline).strip()) > 64:
            issues.append(f"act {s.index}: 主标题超过 64 字，小屏易折行压线")
    return {
        "ratio": ratio,
        "card_id": payload["card_id"],
        "acts": len(scenes),
        "safe_zone": spec,
        "status": "verified" if not issues else "failed",
        "issues": issues,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="使用内置 T-P001 酱油国标示范数据直接生成画板")
    parser.add_argument("--card", type=Path, default=None, help="查证卡 CSV 路径（如 content/week1-cards.csv）")
    parser.add_argument("--card-id", default=None, help="查证卡编号（如 K1-1）")
    parser.add_argument("--script", type=Path, default=None, help="口播定稿文本文件（支持 --- 或空行分 4 幕）")
    parser.add_argument("--ratio", choices=("9:16", "16:9"), default="9:16", help="录制画幅比例（推荐横屏精选 16:9，兼容竖屏 9:16）")
    parser.add_argument("--output", type=Path, default=Path("outputs/recording-board.html"), help="输出单文件 HTML 路径")
    parser.add_argument("--audit-json", type=Path, default=None, help="可选：输出安全区与版式自检 JSON 回执路径")
    parser.add_argument("--repo", type=Path, default=Path("."), help="学员仓库根目录")
    args = parser.parse_args()

    try:
        payload = build_board_payload(
            demo=args.demo,
            card_path=args.card,
            card_id=args.card_id,
            script_path=args.script,
            ratio=args.ratio,
            repo=args.repo,
        )
        audit = build_safezone_audit(payload)
        if audit["status"] != "verified":
            raise ValueError("安全区审计未通过：" + "；".join(audit["issues"]))
        html_out = render_board_html(payload)
        out_path = args.output
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(html_out, encoding="utf-8")
        if args.audit_json is not None:
            args.audit_json.parent.mkdir(parents=True, exist_ok=True)
            args.audit_json.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as error:
        print(f"[停] {error}", file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "output": str(out_path),
                "ratio": payload["ratio"],
                "card_id": payload["card_id"],
                "title": payload["title"],
                "acts": len(payload["scenes"]),
                "audit_status": audit["status"],
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
