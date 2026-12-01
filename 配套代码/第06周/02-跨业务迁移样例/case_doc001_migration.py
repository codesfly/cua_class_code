"""W16 · 非自媒体场景迁移参考样板（对齐第 6 周 DOC001 与 `evidence/migration.json` 契约）。

本脚本演示如何将“业务字段解析 + 准入阻断规则”与“原子写盘 + 明确退出码”拆清，
直接满足第 6 周作业 `evidence/migration.json` 的双路径自动判分契约：
  - 成功路径：审核状态为「已核对」时，原子写出含 `review_status` 的结果 JSON，退出码 0；
  - 失败路径：审核状态为「待核对」或缺失必填字段时，打印中文 `[停]` 报错，**不留任何产物文件**，退出码 1。

`evidence/migration.json` 写法示例（放进学员独立副本 `lessons/ip_assistant_migration/`）：
{
  "dir": "lessons/ip_assistant_migration",
  "field": "review_status",
  "success": {
    "argv": ["python", "lessons/ip_assistant_migration/case_doc001_migration.py", "--input", "lessons/ip_assistant_migration/doc_ok.md", "--output", "{WORK}/ok/result.json"],
    "output": "{WORK}/ok/result.json"
  },
  "failure": {
    "argv": ["python", "lessons/ip_assistant_migration/case_doc001_migration.py", "--input", "lessons/ip_assistant_migration/doc_pending.md", "--output", "{WORK}/bad/result.json"],
    "output": "{WORK}/bad/result.json"
  }
}

跑法：
  python case_doc001_migration.py --demo
  python case_doc001_migration.py --input doc.md --output /tmp/out/result.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile


VALID_REVIEW_STATUS = ("已核对", "待核对")

SAMPLE_OK_DOC = """# 行业资料摘要：冷链温控台账核对
选题 ID：DOC001
审核状态：已核对
来源部门：质控组
"""

SAMPLE_PENDING_DOC = """# 行业资料摘要：季度采购合同待审
选题 ID：DOC002
审核状态：待核对
来源部门：采购组
"""


def parse_document(path: Path) -> dict:
    """解析行业资料 Markdown，提取通用身份字段与新增业务字段 `review_status`。"""
    text = path.read_text(encoding="utf-8")
    title_match = re.search(r"^#\s+(.+)$", text, flags=re.M)
    id_match = re.search(r"^(?:选题\s*ID|文档编号)[：:]\s*([A-Za-z0-9_-]+)\s*$", text, flags=re.M)
    review_match = re.search(r"^审核状态[：:]\s*(\S+)\s*$", text, flags=re.M)
    if not title_match or not id_match:
        raise ValueError("文档缺少标题（# ...）或 选题 ID / 文档编号")
    if not review_match or review_match.group(1) not in VALID_REVIEW_STATUS:
        raise ValueError("文档缺少合法的「审核状态」（仅允许：已核对 / 待核对）")
    owner_match = re.search(r"^来源部门[：:]\s*(.+)$", text, flags=re.M)
    return {
        "topic_id": id_match.group(1),
        "title": title_match.group(1).strip(),
        "domain": "documents",
        "review_status": review_match.group(1),
        "source_owner": owner_match.group(1).strip() if owner_match else "未标注",
        "source_ref": path.name,
    }


def require_document_review(item: dict) -> None:
    """业务准入规则：仅允许「已核对」资料进入加工与落盘，其余必须阻断且不留产物。"""
    if item.get("domain") == "documents" and item.get("review_status") != "已核对":
        raise ValueError(f"document needs human review before processing (status={item.get('review_status')})")


def atomic_write_json(target: Path, payload: dict) -> None:
    """同目录临时文件 + os.replace 原子写盘，保证不会留下半截 JSON。"""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, target)


def run_migration(input_path: Path, output_path: Path) -> dict:
    """执行单份文档迁移：先解析并执行业务准入检查，通过后才原子写盘。"""
    if output_path.exists():
        raise ValueError(f"输出文件已存在，拒绝覆盖：{output_path}")
    item = parse_document(input_path)
    require_document_review(item)
    digest = hashlib.sha256(
        json.dumps(item, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()
    result = {
        **item,
        "input_hash": digest,
        "draft_text": f"待审资料：{item['title']}（审核状态：{item['review_status']}）。",
        "status": "verified",
        "published": False,
    }
    atomic_write_json(output_path, result)
    return result


def run_demo() -> int:
    """在临时目录中演示成功路径（退出 0 有产物）与失败路径（退出 1 无产物）。"""
    with tempfile.TemporaryDirectory(prefix="cua_w16_doc001_") as tmp_str:
        tmp = Path(tmp_str)
        ok_doc = tmp / "doc_ok.md"
        bad_doc = tmp / "doc_pending.md"
        ok_doc.write_text(SAMPLE_OK_DOC, encoding="utf-8")
        bad_doc.write_text(SAMPLE_PENDING_DOC, encoding="utf-8")

        ok_out = tmp / "ok" / "result.json"
        res = run_migration(ok_doc, ok_out)
        print(f"[ok] 成功路径通过：{res['topic_id']} review_status={res['review_status']} → {ok_out}")

        bad_out = tmp / "bad" / "result.json"
        try:
            run_migration(bad_doc, bad_out)
        except ValueError as exc:
            assert not bad_out.exists()
            print(f"[block] 失败路径按预期阻断：{exc}（产物存在={bad_out.exists()}）")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="W16 DOC001 非自媒体迁移双路径参考样板")
    parser.add_argument("--demo", action="store_true", help="在临时目录演示成功与失败双路径")
    parser.add_argument("--input", type=Path, help="输入文档 Markdown 路径")
    parser.add_argument("--output", type=Path, help="成功时写入的结果 JSON 路径")
    args = parser.parse_args(argv)

    if args.demo:
        return run_demo()
    if not args.input or not args.output:
        parser.error("请提供 --demo，或同时提供 --input 与 --output")
    try:
        result = run_migration(args.input, args.output)
    except Exception as exc:
        print(f"[停] {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
