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

    # 原子落盘且不残留临时文件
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
