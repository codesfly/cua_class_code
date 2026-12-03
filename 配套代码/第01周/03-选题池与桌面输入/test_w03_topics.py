"""W03 离线单元测试：topics.py 数据链、冲突保护、自定义赛道参数与 lab_input 护栏。"""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys

W03_DIR = Path(__file__).resolve().parent
TOPICS = W03_DIR / "topics.py"
LAB_INPUT = W03_DIR / "lab_input.py"


def _run_topics(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(TOPICS), *args],
        capture_output=True,
        text=True,
    )


def test_topics_full_pipeline_idempotency_and_bad_input_protection(tmp_path: Path) -> None:
    works = tmp_path / "selected.json"
    works.write_text(
        json.dumps(
            [
                {"work_id": "P001", "title": " 酱油国标  怎么看 ", "plays": 1800, "source_ref": "course:P001"},
                {"work_id": "P003", "title": "代糖配料避坑", "plays": 1200, "source_ref": "course:P003"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    inbox = tmp_path / "inbox.csv"
    pool = tmp_path / "candidates.csv"
    topic_md = tmp_path / "topic.md"
    shutil.copyfile(W03_DIR / "candidates.csv", pool)

    r_prep = _run_topics("prepare", str(works), str(inbox), "--observed-on", "2026-11-07")
    assert r_prep.returncode == 0, r_prep.stderr

    r_add1 = _run_topics("add", str(pool), str(inbox))
    assert r_add1.returncode == 0, r_add1.stderr
    assert "新增 2 条，跳过重复 0 条" in r_add1.stdout

    r_add2 = _run_topics("add", str(pool), str(inbox))
    assert r_add2.returncode == 0, r_add2.stderr
    assert "新增 0 条，跳过重复 2 条" in r_add2.stdout

    before_bytes = pool.read_bytes()
    r_bad = _run_topics("add", str(pool), str(W03_DIR / "inbox.bad.csv"))
    assert r_bad.returncode == 1
    assert "YYYY-MM-DD" in r_bad.stderr
    assert pool.read_bytes() == before_bytes

    r_conflict = _run_topics("add", str(pool), str(W03_DIR / "inbox.conflict.csv"))
    assert r_conflict.returncode == 1
    assert "已被另一条记录使用" in r_conflict.stderr
    assert pool.read_bytes() == before_bytes

    r_same = _run_topics("add", str(pool), str(pool))
    assert r_same.returncode == 1
    assert "不同路径" in r_same.stderr

    r_pick = _run_topics("pick", str(pool), "T-P001", str(topic_md))
    assert r_pick.returncode == 0, r_pick.stderr
    content = topic_md.read_text(encoding="utf-8")
    assert "# 酱油国标 怎么看" in content
    assert "- 选题 ID：T-P001" in content
    assert "- 栏目：配料国标解读" in content
    assert "- 来源：course_sample · course:P001" in content

    # Overwrite refused
    assert _run_topics("pick", str(pool), "T-P001", str(topic_md)).returncode == 1


def test_topics_prepare_custom_series_and_chinese_bad_date_error(tmp_path: Path) -> None:
    works = tmp_path / "selected.json"
    works.write_text(
        json.dumps([{"work_id": "C001", "title": "304不锈钢牌号", "plays": 1500, "source_ref": "spec:C001"}], ensure_ascii=False),
        encoding="utf-8",
    )
    inbox = tmp_path / "custom.csv"
    res = _run_topics(
        "prepare",
        str(works),
        str(inbox),
        "--observed-on",
        "2026-11-08",
        "--series",
        "厨具材质国标",
        "--source-type",
        "archive_asset",
    )
    assert res.returncode == 0, res.stderr
    text = inbox.read_text(encoding="utf-8")
    assert "厨具材质国标,archive_asset,spec:C001,2026-11-08" in text

    bad_date = _run_topics("prepare", str(works), str(tmp_path / "bad.csv"), "--observed-on", "2026-02-30")
    assert bad_date.returncode == 1
    assert "日期须为有效的 YYYY-MM-DD" in bad_date.stderr


def test_lab_input_refuses_host_environment(tmp_path: Path) -> None:
    if Path("/.dockerenv").exists() or Path("/run/.containerenv").exists():
        return
    res = subprocess.run(
        [sys.executable, str(LAB_INPUT), "--mode", "auto", "--output", str(tmp_path / "out.json")],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 1
    assert "课程 Linux 容器" in res.stderr


def test_publish_check_pass_tts_normalization_and_redline_block(tmp_path: Path) -> None:
    publish_check = W03_DIR / "publish_check.py"
    topic_md = tmp_path / "topic.md"
    topic_md.write_text(
        "# 超市挑酱油看哪两行\n\n- 选题 ID：T-P001\n- 栏目：食品日用新国标\n",
        encoding="utf-8",
    )
    pass_receipt = tmp_path / "script_gate.json"
    tts_out = tmp_path / "script.tts.txt"
    r_pass = subprocess.run(
        [
            sys.executable,
            str(publish_check),
            "--topic",
            str(topic_md),
            "--mode",
            "pass",
            "--receipt",
            str(pass_receipt),
            "--tts-out",
            str(tts_out),
        ],
        capture_output=True,
        text=True,
    )
    assert r_pass.returncode == 0, r_pass.stderr
    rec_pass = json.loads(pass_receipt.read_text(encoding="utf-8"))
    assert rec_pass["status"] == "verified"
    assert rec_pass["topic_id"] == "T-P001"
    assert rec_pass["lint_hits"] == 0
    tts_text = tts_out.read_text(encoding="utf-8")
    assert "零点八克每百毫升" in tts_text
    assert "推荐性国标一八一八六之二零二五版" in tts_text

    block_receipt = tmp_path / "redline_block.json"
    blocked_tts = tmp_path / "blocked.tts.txt"
    r_block = subprocess.run(
        [
            sys.executable,
            str(publish_check),
            "--topic",
            str(topic_md),
            "--mode",
            "redline",
            "--receipt",
            str(block_receipt),
            "--tts-out",
            str(blocked_tts),
        ],
        capture_output=True,
        text=True,
    )
    assert r_block.returncode == 2
    assert not blocked_tts.exists()
    rec_block = json.loads(block_receipt.read_text(encoding="utf-8"))
    assert rec_block["status"] == "blocked"
    assert rec_block["topic_id"] == "T-P001"
    assert len(rec_block["blocked_reasons"]) >= 3
