"""W02 离线单元测试：works.py 筛选、坏输入校验、空白 ID 判重与覆写保护。"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

W02_DIR = Path(__file__).resolve().parent
SCRIPT = W02_DIR / "works.py"


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
    )


def test_works_filters_example_and_threshold(tmp_path: Path) -> None:
    out_default = tmp_path / "selected.json"
    res = _run(str(W02_DIR / "works.example.json"), str(out_default))
    assert res.returncode == 0, res.stderr
    data = json.loads(out_default.read_text(encoding="utf-8"))
    assert [row["work_id"] for row in data] == ["P001", "P003"]

    out_high = tmp_path / "high.json"
    res_high = _run(str(W02_DIR / "works.example.json"), str(out_high), "--min-plays", "1500")
    assert res_high.returncode == 0, res_high.stderr
    assert [row["work_id"] for row in json.loads(out_high.read_text(encoding="utf-8"))] == ["P001"]


def test_works_rejects_overwrite_negative_and_missing_parent(tmp_path: Path) -> None:
    out = tmp_path / "selected.json"
    assert _run(str(W02_DIR / "works.second.json"), str(out)).returncode == 0

    dup = _run(str(W02_DIR / "works.second.json"), str(out))
    assert dup.returncode == 1

    neg = _run(str(W02_DIR / "works.example.json"), str(tmp_path / "neg.json"), "--min-plays", "-1")
    assert neg.returncode == 1
    assert "不能为负数" in neg.stderr

    missing_parent = _run(str(W02_DIR / "works.example.json"), str(tmp_path / "no_dir" / "out.json"))
    assert missing_parent.returncode == 1
    assert "输出目录不存在" in missing_parent.stderr


def test_works_bad_inputs_preserve_grade_error_substrings(tmp_path: Path) -> None:
    bad_out = tmp_path / "bad.json"
    res = _run(str(W02_DIR / "works.bad.json"), str(bad_out))
    assert res.returncode == 1
    assert "缺少有效字段 title" in res.stderr
    assert not bad_out.exists()

    cases = [
        ([{"work_id": "P1", "title": "A", "plays": 1000}], "缺少有效字段 source_ref"),
        ([{"work_id": "P1", "title": "A", "plays": True, "source_ref": "c:1"}], "plays 必须是非负整数"),
        ([{"work_id": "P1", "title": "A", "plays": -5, "source_ref": "c:1"}], "plays 必须是非负整数"),
    ]
    for idx, (payload, expected_frag) in enumerate(cases):
        src = tmp_path / f"bad_{idx}.json"
        out = tmp_path / f"bad_out_{idx}.json"
        src.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        r = _run(str(src), str(out))
        assert r.returncode == 1
        assert expected_frag in r.stderr
        assert not out.exists()


def test_works_detects_whitespace_padded_duplicate_work_id(tmp_path: Path) -> None:
    src = tmp_path / "ws_dup.json"
    out = tmp_path / "ws_out.json"
    src.write_text(
        json.dumps(
            [
                {"work_id": "P001", "title": "A", "plays": 1000, "source_ref": "c:1"},
                {"work_id": " P001 ", "title": "B", "plays": 1200, "source_ref": "c:2"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    res = _run(str(src), str(out))
    assert res.returncode == 1
    assert "重复作品 ID：P001" in res.stderr
    assert not out.exists()
