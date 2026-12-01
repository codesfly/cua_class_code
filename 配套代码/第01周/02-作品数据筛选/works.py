"""W2：读取课程模拟作品，按播放量筛选，保留来源；不请求网络。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def read_works(path: Path) -> list[dict[str, Any]]:
    records = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(records, list):
        raise ValueError("输入必须是作品列表")
    seen: set[str] = set()
    for number, row in enumerate(records, 1):
        if not isinstance(row, dict):
            raise ValueError(f"第 {number} 条不是对象")
        for key in ["work_id", "title", "source_ref"]:
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise ValueError(f"第 {number} 条缺少有效字段 {key}")
        if type(row.get("plays")) is not int or row["plays"] < 0:
            raise ValueError(f"第 {number} 条 plays 必须是非负整数")
        normalized_id = row["work_id"].strip()
        if normalized_id in seen:
            raise ValueError(f"重复作品 ID：{normalized_id}")
        seen.add(normalized_id)
    return records


def select_works(records: list[dict[str, Any]], min_plays: int) -> list[dict[str, Any]]:
    """课堂重点：列表、字典、循环、判断与函数。这里是可自主修改的规则。"""
    selected: list[dict[str, Any]] = []
    for work in records:
        if work["plays"] >= min_plays:
            selected.append(work)
    return selected


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--min-plays", type=int, default=1000)
    args = parser.parse_args(argv)
    try:
        if args.min_plays < 0:
            raise ValueError("筛选阈值不能为负数")
        records = read_works(args.input)
        selected = select_works(records, args.min_plays)
        if not args.output.parent.is_dir():
            raise ValueError(f"输出目录不存在：{args.output.parent}，请先创建目录")
        # x 模式拒绝覆盖旧结果；先验证全部输入，再创建输出。
        with args.output.open("x", encoding="utf-8") as handle:
            json.dump(selected, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    except (OSError, ValueError) as error:
        parser.exit(1, f"[停] {error}\n")
    print(f"[ok] 读取 {len(records)} 条，保留 {len(selected)} 条 → {args.output}")
    print("ID：" + (", ".join(work["work_id"] for work in selected) or "无"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
