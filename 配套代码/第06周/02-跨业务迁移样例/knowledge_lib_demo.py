"""第 6 周第 01 节选做示例：口播与跨业务知识库最小通用结构（输入校验 → 原件指纹封存 → SQLite 防重入库 → 带时间戳溯源检索）。

不改动 `lessons/ip_assistant/project.py` 原有约定，演示如何把「通用程序层」与「行业业务规则层」拆开：
  - 通用程序层：置信度白名单、采样局限必填、SHA-256 原件防覆盖、BEGIN IMMEDIATE 事务与片段防重、JOIN 联表溯源检索；
  - 业务规则层：随 `domain` 切换（`ip` 内容研究 `T-P001` / `documents` 行业台账 `DOC001` / `meeting` 会议纪要 `MTG-01`）。

跑法：
  python knowledge_lib_demo.py
  python knowledge_lib_demo.py --demo
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import sqlite3
import tempfile

# 对应一手核实（PRIMARY）、二手汇总（SECONDARY）、未核转述（UNVERIFIED）三级来源
ALLOWED_TIERS = {"PRIMARY", "SECONDARY", "UNVERIFIED"}


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def init_kb(db_path: Path | str) -> sqlite3.Connection:
    db = sqlite3.connect(str(db_path), timeout=5)
    db.execute(
        "CREATE TABLE IF NOT EXISTS sources("
        "work_id TEXT PRIMARY KEY, domain TEXT NOT NULL, source_tier TEXT NOT NULL, "
        "asr_raw_hash TEXT NOT NULL, sampling_limitations TEXT NOT NULL)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS segments("
        "seg_id TEXT PRIMARY KEY, work_id TEXT NOT NULL, start_sec REAL NOT NULL, "
        "end_sec REAL NOT NULL, raw_text TEXT NOT NULL, errata_note TEXT NOT NULL)"
    )
    db.commit()
    return db


def ingest_transcript(
    db: sqlite3.Connection,
    *,
    work_id: str,
    domain: str,
    source_tier: str,
    raw_text_full: str,
    segments: list[dict],
    sampling_limitations: str,
    for_formal_conclusion: bool = False,
) -> dict:
    if source_tier not in ALLOWED_TIERS:
        raise ValueError(f"非法置信度等级: {source_tier}")
    if not sampling_limitations.strip():
        raise ValueError("缺少文末四项采样局限声明，拒绝入库")
    if source_tier == "UNVERIFIED" and for_formal_conclusion:
        raise ValueError("规则拦截：未核转述（UNVERIFIED）禁止直接进入正式结论区")

    raw_hash = sha256_text(raw_text_full)
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT asr_raw_hash FROM sources WHERE work_id=?",
            (work_id,),
        ).fetchone()
        if row and row[0] != raw_hash:
            raise ValueError(f"{work_id} 原始转写哈希冲突，拒绝覆盖封存原件")
        if not row:
            db.execute(
                "INSERT INTO sources VALUES (?, ?, ?, ?, ?)",
                (work_id, domain, source_tier, raw_hash, sampling_limitations),
            )
        added = 0
        for seg in segments:
            seg_id = sha256_text(
                f"{work_id}:{seg['start']}:{seg['end']}:{seg['text']}"
            )[:16]
            added += db.execute(
                "INSERT OR IGNORE INTO segments VALUES (?, ?, ?, ?, ?, ?)",
                (
                    seg_id,
                    work_id,
                    float(seg["start"]),
                    float(seg["end"]),
                    str(seg["text"]),
                    str(seg.get("errata", "")),
                ),
            ).rowcount
    return {"work_id": work_id, "domain": domain, "asr_raw_hash": raw_hash, "inserted": added}


def search_traceable(db: sqlite3.Connection, keyword: str) -> list[dict]:
    like = f"%{keyword}%"
    rows = db.execute(
        "SELECT s.work_id, src.domain, src.source_tier, s.start_sec, s.end_sec, "
        "s.raw_text, s.errata_note, src.sampling_limitations "
        "FROM segments s JOIN sources src ON s.work_id = src.work_id "
        "WHERE s.raw_text LIKE ? OR s.errata_note LIKE ? "
        "ORDER BY s.work_id, s.start_sec",
        (like, like),
    ).fetchall()
    return [
        {
            "work_id": r[0],
            "domain": r[1],
            "source_tier": r[2],
            "window": f"{r[3]:.1f}s-{r[4]:.1f}s",
            "raw_text": r[5],
            "errata_note": r[6] or "无勘误",
            "sampling_limitations": r[7],
            "needs_human_verify": True,
        }
        for r in rows
    ]


def run_demo() -> int:
    with tempfile.TemporaryDirectory(prefix="cua_kb_demo_") as tmp_dir:
        db = init_kb(Path(tmp_dir) / "kb.sqlite")
        try:
            r_ip = ingest_transcript(
                db,
                work_id="T-P001",
                domain="ip",
                source_tier="PRIMARY",
                raw_text_full="先看配料表和十八幺八六标准，氨肌酸态淡不低于零点八克。",
                segments=[
                    {
                        "start": 12.0,
                        "end": 18.5,
                        "text": "先看配料表和十八幺八六标准，氨肌酸态淡不低于零点八克。",
                        "errata": "十八幺八六 -> GB/T 18186；氨肌酸态淡 -> 氨基酸态氮",
                    }
                ],
                sampling_limitations="已核对公开国标原件；样本 N=5（超市实拍）；已登录查证；受控示例 T-P001",
                for_formal_conclusion=True,
            )
            print(f"[ok] 入库成功：{r_ip['work_id']} ({r_ip['domain']})，新增片段 {r_ip['inserted']} 条")

            r_doc = ingest_transcript(
                db,
                work_id="DOC001",
                domain="documents",
                source_tier="PRIMARY",
                raw_text_full="冷链温控抽检记录须对照 GB/T 18186 储运要求逐批复核。",
                segments=[
                    {
                        "start": 0.0,
                        "end": 6.0,
                        "text": "冷链温控抽检记录须对照 GB/T 18186 储运要求逐批复核。",
                        "errata": "",
                    }
                ],
                sampling_limitations="质控组台账原件核对；2026-06 批次 N=12；内网只读样本；迁移基准 DOC001",
            )
            print(f"[ok] 跨场景复用：{r_doc['work_id']} ({r_doc['domain']})，新增片段 {r_doc['inserted']} 条")

            r_mtg = ingest_transcript(
                db,
                work_id="MTG-01",
                domain="meeting",
                source_tier="SECONDARY",
                raw_text_full="季度复盘纪要：包装标签须补齐 GB/T 18186 等级核对环节。",
                segments=[
                    {
                        "start": 45.0,
                        "end": 53.0,
                        "text": "季度复盘纪要：包装标签须补齐 GB/T 18186 等级核对环节。",
                        "errata": "待法务复核执行日期",
                    }
                ],
                sampling_limitations="会议录音初稿；单次例会 N=1；无外部平台依赖；内部纪要重构样本",
            )
            print(f"[ok] 跨场景复用：{r_mtg['work_id']} ({r_mtg['domain']})，新增片段 {r_mtg['inserted']} 条")

            try:
                ingest_transcript(
                    db,
                    work_id="RUMOR-01",
                    domain="ip",
                    source_tier="UNVERIFIED",
                    raw_text_full="某网传帖子称喝酱油能调理肠胃。",
                    segments=[{"start": 0.0, "end": 4.0, "text": "某网传帖子称喝酱油能调理肠胃。"}],
                    sampling_limitations="未核网传截图；N=1；未登录；反面拦截示例",
                    for_formal_conclusion=True,
                )
            except ValueError as exc:
                print(f"[block] 未核内容按规则拦截：{exc}")

            hits = search_traceable(db, "GB/T 18186")
            print(f"[trace] 检索 'GB/T 18186' 命中 {len(hits)} 条跨场景可溯源记录：")
            for item in hits:
                print(
                    f"  - {item['work_id']} ({item['domain']}/{item['source_tier']}) "
                    f"@ {item['window']} | 勘误：{item['errata_note']} | 待人工复核={item['needs_human_verify']}"
                )
        finally:
            db.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="口播与跨业务知识库最小通用结构示例")
    parser.add_argument("--demo", action="store_true", help="在临时目录运行三场景入库、拦截与溯源演示")
    parser.parse_args(argv)
    return run_demo()


if __name__ == "__main__":
    raise SystemExit(main())
