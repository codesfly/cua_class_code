"""查证卡与标准号白名单：让“国标科普”的每一句话都能追到一个真实存在的标准号、一张本人实拍和一处原文条款。

被 creator_draft_box.py（真实账号草稿箱门禁）与 配套代码/grading/grade.py（每周查证卡检查）共用。
它能拦住“编造标准号”“没有现实锚点”“同一张照片反复用”；拦不住“照片是真的但判断是错的”，那部分靠讲师抽查。
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path

WHITELIST = Path(__file__).with_name("gb_whitelist.json")
CARD_HEADER = ["observed_on", "card_id", "title", "gb_code", "clause", "photo", "gb_shot", "judgement", "rejected"]
CODE_RE = re.compile(r"(GB|QB)\s*(/\s*T)?\s*(\d{3,6}(?:\.\d+)?)(?:\s*[-—–]\s*(\d{4}))?", re.IGNORECASE)
SPEC_RE = re.compile(r"^SPEC\s*:\s*([ACDEF])\s*:\s*(\S.{1,80})$", re.IGNORECASE)
BIZ_RE = re.compile(r"^BIZ\s*:\s*([A-Za-z0-9_-]{2,24})\s*:\s*(\S.{1,80})$", re.IGNORECASE)
TRACK_PREFIX_RE = re.compile(r"^(?:SPEC|BIZ)\s*:", re.IGNORECASE)
MIN_PHOTO_BYTES = 20_000
HEIF_IMAGE_BRANDS = frozenset({
    b"heic", b"heix", b"hevc", b"heim", b"heis",
    b"avif", b"avis", b"mif1", b"msf1",
})


def is_heif_image_header(head: bytes) -> bool:
    """仅认 HEIC/AVIF 图片容器 brand，拒绝 mp41/mp42/isom/qt 等视频文件。"""
    if len(head) < 12 or head[4:8] != b"ftyp":
        return False
    return head[8:12].lower() in HEIF_IMAGE_BRANDS


def is_supported_image_header(head: bytes) -> bool:
    return (
        head.startswith(b"\xff\xd8\xff")
        or head.startswith(b"\x89PNG")
        or (len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP")
        or is_heif_image_header(head)
    )


def dhash(path: Path | str, hash_size: int = 8) -> int | None:
    """计算 9x8 灰度 64-bit 差异感知哈希（供 photo_dupes.py / grade.py 抗重压缩查重）。"""
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.BICUBIC)
        with Image.open(Path(path)) as img:
            gray = img.convert("L").resize((hash_size + 1, hash_size), resample)
            pixels = list(gray.getdata())
    except Exception:
        return None
    bits = 0
    row_width = hash_size + 1
    for y in range(hash_size):
        offset = y * row_width
        for x in range(hash_size):
            bits = (bits << 1) | (1 if pixels[offset + x + 1] > pixels[offset + x] else 0)
    return bits


def hamming_distance(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def normalize(code: str) -> str | None:
    m = CODE_RE.fullmatch(code.strip()) or CODE_RE.search(code)
    if not m:
        return None
    prefix = m.group(1).upper()
    return f"{prefix}{'/T' if m.group(2) else ''} {m.group(3)}" + (f"-{m.group(4)}" if m.group(4) else "")


def parse_anchor(code: str) -> tuple[str, str] | None:
    """解析三轨锚点标识：('gb'|'spec'|'biz', normalized_value)；无效返回 None。"""
    raw = (code or "").strip()
    if not raw:
        return None
    m_spec = SPEC_RE.match(raw)
    if m_spec:
        return ("spec", f"SPEC:{m_spec.group(1).upper()}:{m_spec.group(2).strip()}")
    m_biz = BIZ_RE.match(raw)
    if m_biz:
        return ("biz", f"BIZ:{m_biz.group(1).upper()}:{m_biz.group(2).strip()}")
    if TRACK_PREFIX_RE.match(raw):
        return None
    norm = normalize(raw)
    return ("gb", norm) if norm else None


def load_whitelist(path: Path | str | None = None) -> set[str]:
    data = json.loads(Path(path or WHITELIST).read_text(encoding="utf-8"))
    return {norm for row in data["standards"] if (norm := normalize(row["code"]))}


def is_listed(code: str, listed: set[str]) -> bool:
    norm = normalize(code)
    if not norm:
        return False
    if "-" in norm.split(" ", 1)[1]:
        return norm in listed
    return any(x.split("-")[0] == norm for x in listed)  # 没写年份：编号存在即可


def code_matches_card(cited_code: str, card_gb_code: str) -> bool:
    """核对正文引用的标准号与查证卡一致：基础号匹配，双方均含年份时年份也必须一致。"""
    c_norm = normalize(cited_code)
    k_norm = normalize(card_gb_code)
    if not c_norm or not k_norm:
        return False
    if c_norm.split("-")[0] != k_norm.split("-")[0]:
        return False
    if "-" in c_norm.split(" ", 1)[1] and "-" in k_norm.split(" ", 1)[1]:
        return c_norm == k_norm
    return True


def codes_in(text: str) -> list[str]:
    return [m.group(0) for m in CODE_RE.finditer(text)]


def check_codes(text: str, *, require: bool, listed: set[str] | None = None) -> None:
    listed = listed if listed is not None else load_whitelist()
    found = codes_in(text)
    if require and not found:
        raise ValueError("compliance redline triggered: require verified GB standard number (e.g. GB/T 18186)")
    unknown = [c for c in found if not is_listed(c, listed)]
    if unknown:
        raise ValueError(f"compliance redline triggered: standard {unknown[0]!r} not in course whitelist; "
                         "verify it on the official platform and ask the instructor to add it, "
                         "otherwise only quote the package label text")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def has_exif(path: Path) -> bool:
    with path.open("rb") as handle:
        head = handle.read(65536)
    if head.startswith(b"\xff\xd8\xff"):
        return b"Exif\x00\x00" in head
    if head.startswith(b"\x89PNG"):
        return b"eXIf" in head
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return b"EXIF" in head
    if head[4:8] == b"ftyp":
        return b"Exif" in head
    return False


def read_cards(path: Path | str) -> list[dict]:
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != CARD_HEADER:
            raise ValueError("查证卡表头须为 " + ",".join(CARD_HEADER))
        return [{k: (v or "").strip() for k, v in row.items()} for row in reader]


def card_problems(card: dict, repo: Path, listed: set[str]) -> list[str]:
    """单张卡的硬性问题；返回空列表表示通过。"""
    problems = []
    cid = card.get("card_id") or "?"
    blank = [k for k in CARD_HEADER if not card.get(k)]
    if blank:
        problems.append(f"{cid}: 空字段 {','.join(blank)}")
    raw_code = card.get("gb_code", "")
    anchor = parse_anchor(raw_code) if raw_code else None
    if raw_code:
        if not anchor:
            problems.append(
                f"{cid}: gb_code 格式无效（支持白名单 GB 标准号 / 跨赛道 SPEC:<A|C|D|E|F>:<公开参数源> / 纯工程 BIZ:<业务域>:<单据规则>）：{raw_code}"
            )
        elif anchor[0] == "gb" and not is_listed(raw_code, listed):
            problems.append(f"{cid}: 标准号 {raw_code} 不在白名单（先到官方平台核实，再请讲师加入）")
    if anchor and anchor[0] == "gb":
        scan_text = f"{card.get('title', '')} {card.get('clause', '')} {card.get('judgement', '')}"
    else:
        scan_text = f"{raw_code} {card.get('title', '')} {card.get('clause', '')} {card.get('judgement', '')}"
    unknown = [c for c in codes_in(scan_text) if not is_listed(c, listed)]
    if unknown:
        problems.append(f"{cid}: 含未在白名单的 GB 标准号 {unknown[0]}（先到官方平台核实，再请讲师加入）")
    resolved_images: dict[str, Path] = {}
    for field in ("photo", "gb_shot"):
        rel = card.get(field)
        if not rel:
            continue
        p = (repo / rel).resolve()
        if repo.resolve() not in p.parents or not p.is_file():
            problems.append(f"{cid}: {field} 文件不存在或不在仓库内：{rel}")
            continue
        with p.open("rb") as handle:
            head = handle.read(32)
        if not is_supported_image_header(head):
            problems.append(f"{cid}: {field} 不是图片：{rel}")
            continue
        if field == "photo" and p.stat().st_size < MIN_PHOTO_BYTES:
            problems.append(f"{cid}: 实拍照片过小（<20KB），疑似缩略图或截图")
        resolved_images[field] = p
    if "photo" in resolved_images and "gb_shot" in resolved_images:
        same_path = resolved_images["photo"] == resolved_images["gb_shot"]
        same_bytes = same_path or sha256(resolved_images["photo"]) == sha256(resolved_images["gb_shot"])
        if same_bytes:
            problems.append(f"{cid}: 实拍与原文截图是同一个文件")
    elif card.get("photo") and card.get("photo") == card.get("gb_shot"):
        problems.append(f"{cid}: 实拍与原文截图是同一个文件")
    return problems
