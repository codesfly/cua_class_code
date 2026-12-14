from __future__ import annotations

from datetime import date
import importlib.util
import json
from pathlib import Path

import pytest


def _load(name: str):
    path = Path(__file__).with_name(f"{name}.py")
    spec = importlib.util.spec_from_file_location(f"w16_{name}", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


ambiguity_mod = _load("ambiguity")
docs_mod = _load("case_docs")
content_mod = _load("case_content")
messages_mod = _load("case_messages")
migration_mod = _load("case_doc001_migration")
kb_demo_mod = _load("knowledge_lib_demo")


def test_ambiguity_eof_fails_closed(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _p="": (_ for _ in ()).throw(EOFError()))
    assert ambiguity_mod.main(["--demo"]) == 1


def test_ambiguity_happy_path_answers_all(monkeypatch):
    answers = iter(["1", "销量", "柱状", "y"])
    monkeypatch.setattr("builtins.input", lambda _p="": next(answers))
    assert ambiguity_mod.main(["--demo"]) == 0


def test_case_docs_cleaners_atomic_state_and_inbox_isolation(tmp_path):
    assert docs_mod.clean_amount(True) is None
    assert docs_mod.clean_amount(False) is None
    assert docs_mod.clean_amount("¥1,200.50 元") == 1200.5
    assert docs_mod.clean_date(date(2025, 12, 31)) == "2025-12-31"
    assert docs_mod.clean_date("2026-01-05") == "2026-01-05"
    assert docs_mod.clean_date("2025-12-31") < docs_mod.clean_date("2026-01-05")

    # 原子写入文件且不残留临时文件
    state_file = tmp_path / "state.json"
    docs_mod.save_state({"k": {"key": "1", "via": "直读", "rows": []}}, state_file)
    assert docs_mod.load_state(state_file)["k"]["via"] == "直读"
    assert not list(tmp_path.glob("*.tmp"))

    # --inbox 独立目录不与 --demo 混用
    inbox = tmp_path / "my_inbox"
    inbox.mkdir()
    (inbox / "a.csv").write_text("日期,金额\n2025-12-30,100\n2026-01-02,200\n", encoding="utf-8")
    wd_demo, _, _ = docs_mod.resolve_workdir(None)
    wd_inbox, _, _ = docs_mod.resolve_workdir(inbox)
    assert wd_inbox != wd_demo

    custom_work = tmp_path / "work"
    assert docs_mod.main(["--inbox", str(inbox), "--workdir", str(custom_work)]) == 0
    summary_md = (custom_work / "产出" / "汇总.md").read_text(encoding="utf-8")
    assert summary_md.index("2025-12-30") < summary_md.index("2026-01-02")


def test_case_docs_empty_xlsx_does_not_crash(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    empty_xlsx = tmp_path / "empty.xlsx"
    wb = openpyxl.Workbook()
    wb.save(empty_xlsx)
    wb.close()
    assert docs_mod.read_xlsx_rows(empty_xlsx) == []


def test_case_content_blocks_file_scheme_and_xxe_and_preserves_atom_first_entry():
    with pytest.raises(ValueError, match="仅允许 http/https"):
        content_mod.fetch_feed("file:///etc/passwd")

    with pytest.raises(ValueError, match="DOCTYPE/ENTITY"):
        content_mod.parse_feed_xml(b'<!DOCTYPE foo [<!ENTITY xxe "boom">]><rss></rss>')

    atom_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<feed xmlns="http://www.w3.org/2005/Atom">'
        "<title>Feed Name</title>"
        "<entry><title>First Real Entry</title></entry>"
        "<entry><title>Second Real Entry</title></entry>"
        "</feed>"
    ).encode("utf-8")
    entries = content_mod.parse_feed_xml(atom_xml, host="example.com")
    assert [e["title"] for e in entries] == ["First Real Entry", "Second Real Entry"]

    draft = content_mod.draft_fake("自定义报销核对主题")
    assert "自定义报销核对主题" in draft


def test_case_messages_sanitizes_sender_path_traversal(tmp_path):
    saved = messages_mod.save_outgoing(
        {"id": "abcd1234", "from": "../../客户/部门:重要", "category": "课程", "urgent": True, "text": "你好"},
        "收到，稍后回复",
        outbox=tmp_path,
    )
    assert saved.resolve().is_relative_to(tmp_path.resolve())
    assert saved.parent == tmp_path.resolve()
    assert saved.exists()


def test_case_doc001_migration_success_and_failure_contract(tmp_path):
    ok_doc = tmp_path / "ok.md"
    ok_doc.write_text(migration_mod.SAMPLE_OK_DOC, encoding="utf-8")
    ok_out = tmp_path / "ok" / "result.json"
    assert migration_mod.main(["--input", str(ok_doc), "--output", str(ok_out)]) == 0
    data = json.loads(ok_out.read_text(encoding="utf-8"))
    assert data["topic_id"] == "DOC001"
    assert data["review_status"] == "已核对"
    assert data["published"] is False

    bad_doc = tmp_path / "bad.md"
    bad_doc.write_text(migration_mod.SAMPLE_PENDING_DOC, encoding="utf-8")
    bad_out = tmp_path / "bad" / "result.json"
    assert migration_mod.main(["--input", str(bad_doc), "--output", str(bad_out)]) == 1
    assert not bad_out.exists()


@pytest.mark.parametrize(
    ("scenario", "expected_field", "expected_id"),
    [
        ("ecommerce", "cma_report_no", "SKU-304-01"),
        ("erp_quote", "gross_margin_pct", "RFQ-2026-108"),
        ("bidding", "standard_status", "BID-2026-042"),
        ("store_ticket", "risk_level", "TKT-2026-519"),
    ],
)
def test_four_industry_migration_samples_dual_path(tmp_path, capsys, scenario, expected_field, expected_id):
    samples_dir = Path(__file__).with_name("samples")
    ok_input = samples_dir / f"{scenario}_ok.md"
    bad_input = samples_dir / f"{scenario}_bad.md"
    assert ok_input.is_file() and bad_input.is_file()

    ok_out = tmp_path / scenario / "ok" / "result.json"
    assert migration_mod.main(["--scenario", scenario, "--input", str(ok_input), "--output", str(ok_out)]) == 0
    payload = json.loads(ok_out.read_text(encoding="utf-8"))
    assert payload["topic_id"] == expected_id
    assert payload["scenario"] == scenario
    assert expected_field in payload
    assert payload["status"] == "verified"
    assert payload["published"] is False
    assert not list(ok_out.parent.glob("*.tmp"))

    capsys.readouterr()
    bad_out = tmp_path / scenario / "bad" / "result.json"
    assert migration_mod.main(["--scenario", scenario, "--input", str(bad_input), "--output", str(bad_out)]) == 1
    err = capsys.readouterr().err
    assert "[停]" in err
    assert not bad_out.exists()


def test_industry_migration_edge_cases_and_full_demo(tmp_path):
    assert migration_mod.main(["--demo"]) == 0

    # 低毛利外贸单若获得「已特批」应允许生成待发草稿
    approved_rfq = tmp_path / "rfq_approved.md"
    approved_rfq.write_text(
        "# 特批战略客户询盘单\n文档编号：RFQ-2026-199\n场景类型：erp_quote\n"
        "桌面ERP回执：ERP-VERIFIED-9099\n测算毛利率：14.0\n主管特批：已特批\n",
        encoding="utf-8",
    )
    approved_out = tmp_path / "approved" / "result.json"
    assert migration_mod.main(["--input", str(approved_rfq), "--output", str(approved_out)]) == 0
    assert json.loads(approved_out.read_text(encoding="utf-8"))["approval_status"] == "已特批"

    # 招投标遇到不存在日历日（如 2026-02-30）必须失败即停且零残留
    bad_date_bid = tmp_path / "bid_bad_date.md"
    bad_date_bid.write_text(
        "# 错日期投标单\n文档编号：BID-2026-999\n场景类型：bidding\n"
        "引用标准号：GB 40070-2021\n公示查证状态：现行\n资质有效期至：2026-02-30\n开标日期：2026-02-01\n",
        encoding="utf-8",
    )
    bad_date_out = tmp_path / "bad_date" / "result.json"
    assert migration_mod.main(["--input", str(bad_date_bid), "--output", str(bad_date_out)]) == 1
    assert not bad_date_out.exists()


def test_knowledge_lib_demo_traceable_and_guards(tmp_path):
    assert kb_demo_mod.main(["--demo"]) == 0
    db = kb_demo_mod.init_kb(tmp_path / "test_kb.sqlite")
    try:
        res1 = kb_demo_mod.ingest_transcript(
            db,
            work_id="T-P001",
            domain="ip",
            source_tier="PRIMARY",
            raw_text_full="十八幺八六酱油标准",
            segments=[{"start": 3.0, "end": 7.5, "text": "十八幺八六酱油标准", "errata": "GB/T 18186"}],
            sampling_limitations="已核原件；N=1；已登录；示例",
            for_formal_conclusion=True,
        )
        assert res1["inserted"] == 1
        # 同一原件重复导入应幂等不增行
        res2 = kb_demo_mod.ingest_transcript(
            db,
            work_id="T-P001",
            domain="ip",
            source_tier="PRIMARY",
            raw_text_full="十八幺八六酱油标准",
            segments=[{"start": 3.0, "end": 7.5, "text": "十八幺八六酱油标准", "errata": "GB/T 18186"}],
            sampling_limitations="已核原件；N=1；已登录；示例",
        )
        assert res2["inserted"] == 0

        # 篡改封存原件必须抛错拦截
        with pytest.raises(ValueError, match="哈希冲突"):
            kb_demo_mod.ingest_transcript(
                db,
                work_id="T-P001",
                domain="ip",
                source_tier="PRIMARY",
                raw_text_full="被改动的转写原文",
                segments=[],
                sampling_limitations="已核原件；N=1；已登录；示例",
            )

        # 未核转述禁止进入正式结论
        with pytest.raises(ValueError, match="规则拦截"):
            kb_demo_mod.ingest_transcript(
                db,
                work_id="BAD-01",
                domain="ip",
                source_tier="UNVERIFIED",
                raw_text_full="网传说法",
                segments=[],
                sampling_limitations="未核；N=1；未登录；示例",
                for_formal_conclusion=True,
            )

        hits = kb_demo_mod.search_traceable(db, "GB/T 18186")
        assert len(hits) == 1
        assert hits[0]["work_id"] == "T-P001"
        assert hits[0]["needs_human_verify"] is True
    finally:
        db.close()
