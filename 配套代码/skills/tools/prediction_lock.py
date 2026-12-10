#!/usr/bin/env python3
"""发布前预测 SHA-256 指纹保存与事后防篡改核验工具（跨 AI 编程工具通用）。

设计目的：
- 替代依赖单一编辑器私有 Hook 的锁文件机制，让 Claude Code、Codex、Gemini CLI、Cursor
  以及纯网页端 AI 用户都能用同一条确定性命令封存发前预测。
- `lock`：检查预测文件已包含 `## 预测`（且非空、具备 5 项核心预测行）与文末 `## 复盘` 占位，
  对 `## 预测` 区段计算规范化 SHA-256 指纹并写入同目录 `.prediction-locks.json`。已封存文件拒绝重复覆盖。
- `verify`：在 T+3 追加 `## 复盘` 前后重新计算 `## 预测` 区段 SHA-256，与封存记录比对；
  允许在 `## 预测` 上方补填发布时间/链接、允许在 `## 复盘` 下方追加复盘数据，
  但只要 `## 预测` 区段被改动哪怕一个字符，立即返回退出码 2 报警。
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

PREDICT_HEADING_RE = re.compile(r"^##\s+预测(?:\s+v\d+)?\s*$", re.MULTILINE)
RETRO_HEADING_RE = re.compile(r"^##\s+复盘\s*$", re.MULTILINE)


def extract_prediction_section(markdown_text: str) -> str:
    """提取 `## 预测` 到 `## 复盘` 之间的正文区段（规范化行尾空白）。"""
    text = markdown_text.replace("\r\n", "\n")
    m_pred = PREDICT_HEADING_RE.search(text)
    if not m_pred:
        raise ValueError("未找到二级标题 `## 预测`，请按标准模板建立预测文件。")
    m_retro = RETRO_HEADING_RE.search(text, pos=m_pred.end())
    if not m_retro:
        raise ValueError("文件末尾缺少 `## 复盘` 二级标题占位，无法划定预测封存边界。")

    raw_body = text[m_pred.end() : m_retro.start()]
    norm_lines = [line.rstrip() for line in raw_body.strip().splitlines()]
    normalized = "\n".join(norm_lines).strip()
    if not normalized:
        raise ValueError("`## 预测` 区段内容为空，请先写完五行预测再执行封存。")
    return normalized


def count_prediction_items(pred_body: str) -> int:
    """统计预测区段中的条目行数（列表项或编号行）。"""
    items = [
        ln
        for ln in pred_body.splitlines()
        if re.match(r"^\s*(?:[-*+]|\d+[.)、])\s+\S+", ln)
    ]
    return len(items)


def compute_sha256(pred_body: str) -> str:
    return hashlib.sha256(pred_body.encode("utf-8")).hexdigest()


def _lock_store_path(target_file: Path) -> Path:
    return target_file.resolve().parent / ".prediction-locks.json"


def _load_locks(store_path: Path) -> dict[str, dict[str, object]]:
    if not store_path.is_file():
        return {}
    data = json.loads(store_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"封存记录格式损坏：{store_path}")
    return data


def _save_locks(store_path: Path, locks: dict[str, dict[str, object]]) -> None:
    tmp = store_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(locks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(store_path)


def cmd_lock(target: Path, min_items: int = 5) -> int:
    if not target.is_file():
        sys.stderr.write(f"[停] 预测文件不存在：{target}\n")
        return 1

    store = _lock_store_path(target)
    locks = _load_locks(store)
    key = target.name
    if key in locks:
        sys.stderr.write(
            f"[停] {key} 已于 {locks[key].get('locked_at')} 封存（sha256={str(locks[key].get('sha256'))[:12]}...），拒绝重复覆盖。\n"
        )
        return 2

    try:
        body = extract_prediction_section(target.read_text(encoding="utf-8-sig"))
    except ValueError as exc:
        sys.stderr.write(f"[停] {exc}\n")
        return 2

    item_count = count_prediction_items(body)
    if item_count < min_items:
        sys.stderr.write(
            f"[停] `## 预测` 区段当前仅有 {item_count} 条预测项（要求至少 {min_items} 行完整预期），请补齐后再封存。\n"
        )
        return 2

    digest = compute_sha256(body)
    locked_at = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    locks[key] = {
        "file": key,
        "sha256": digest,
        "item_count": item_count,
        "locked_at": locked_at,
    }
    _save_locks(store, locks)
    print(
        json.dumps(
            {
                "status": "locked",
                "file": key,
                "sha256": digest,
                "item_count": item_count,
                "locked_at": locked_at,
                "lock_store": str(store),
            },
            ensure_ascii=False,
        )
    )
    return 0


def cmd_verify(target: Path) -> int:
    if not target.is_file():
        sys.stderr.write(f"[停] 预测文件不存在：{target}\n")
        return 1

    store = _lock_store_path(target)
    locks = _load_locks(store)
    key = target.name
    if key not in locks:
        sys.stderr.write(f"[停] 未找到 {key} 的发前封存记录（{store}），不能当作有效的发前预测样本。\n")
        return 2

    try:
        body = extract_prediction_section(target.read_text(encoding="utf-8-sig"))
    except ValueError as exc:
        sys.stderr.write(f"[停] {exc}\n")
        return 2

    actual_hash = compute_sha256(body)
    expected_hash = str(locks[key].get("sha256", ""))
    if actual_hash != expected_hash:
        sys.stderr.write(
            f"[停] 预测段完整性校验未通过！封存指纹 {expected_hash[:12]}... 与当前 {actual_hash[:12]}... 不一致，预测原文已被事后修改。\n"
        )
        return 2

    print(
        json.dumps(
            {
                "status": "verified",
                "file": key,
                "sha256": actual_hash,
                "locked_at": locks[key].get("locked_at"),
            },
            ensure_ascii=False,
        )
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)

    p_lock = sub.add_parser("lock", help="封存预测文件的 `## 预测` 区段并记录 SHA-256 指纹")
    p_lock.add_argument("--file", type=Path, required=True, help="预测 Markdown 文件路径")
    p_lock.add_argument("--min-items", type=int, default=5, help="最少预测条目数（默认 5）")

    p_ver = sub.add_parser("verify", help="核验 `## 预测` 区段与发前封存指纹是否完全一致")
    p_ver.add_argument("--file", type=Path, required=True, help="预测 Markdown 文件路径")

    args = parser.parse_args(argv)
    if args.action == "lock":
        return cmd_lock(args.file, min_items=args.min_items)
    return cmd_verify(args.file)


if __name__ == "__main__":
    raise SystemExit(main())
