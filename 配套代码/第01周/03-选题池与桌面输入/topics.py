"""把观察追加进候选池，从中选一条交给写稿。"""
from __future__ import annotations

import argparse
import csv
from datetime import date
import json
from pathlib import Path
import re
import tempfile

FIELDS: tuple[str, ...] = ("topic_id", "title", "series", "source_type", "source_ref", "observed_on")


def _normalize_text(value: str) -> str:
    return " ".join(value.split())


def _parse_iso_date(raw: str, context: str) -> str:
    cleaned = _normalize_text(raw)
    try:
        parsed = date.fromisoformat(cleaned)
    except ValueError as error:
        raise ValueError(f"{context}须为有效的 YYYY-MM-DD") from error
    if parsed.isoformat() != cleaned:
        raise ValueError(f"{context}须为 YYYY-MM-DD")
    return cleaned


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError(f"{path} 的表头须与课程模板一致")

        rows: list[dict[str, str]] = []
        for number, row in enumerate(reader, start=2):
            if None in row or any(not value or not value.strip() for value in row.values()):
                raise ValueError(f"{path} 第 {number} 行缺字段或列数不符")
            normalized = {key: _normalize_text(value) for key, value in row.items()}
            normalized["observed_on"] = _parse_iso_date(
                normalized["observed_on"], f"{path} 第 {number} 行日期"
            )
            if not re.fullmatch(r"[A-Za-z0-9_-]+", normalized["topic_id"]):
                raise ValueError(f"{path} 第 {number} 行 ID 只允许字母、数字、下划线和连字符")
            rows.append(normalized)
        return rows


def write_pool(path: Path, rows: list[dict[str, str]]) -> None:
    # 同目录先写完临时文件，避免出错时留下半张表。
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=path.parent, delete=False,
        ) as handle:
            temporary = Path(handle.name)
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        temporary.replace(path)
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


def add(pool: Path, inbox: Path) -> None:
    if pool.resolve() == inbox.resolve():
        raise ValueError("候选池和导入文件要用不同路径")
    rows = read_rows(pool)
    known = {row["topic_id"]: row for row in rows}
    titles = {row["title"].casefold() for row in rows}
    if len(known) != len(rows) or len(titles) != len(rows):
        raise ValueError("现有候选池含重复 ID 或标题，请先核对")

    added = skipped = 0
    for row in read_rows(inbox):
        previous = known.get(row["topic_id"])
        title = row["title"].casefold()
        if previous and previous != row:
            raise ValueError(f'选题 ID {row["topic_id"]} 已被另一条记录使用')
        if previous:
            skipped += 1
            continue
        if title in titles:
            raise ValueError(f"标题已属于另一个 ID：{row['title']}，请人工核对")
        rows.append(row)
        known[row["topic_id"]] = row
        titles.add(title)
        added += 1

    if added:
        write_pool(pool, rows)
    print(f"[ok] 新增 {added} 条，跳过重复 {skipped} 条 → {pool}")


def pick(pool: Path, topic_id: str, output: Path) -> None:
    matches = [row for row in read_rows(pool) if row["topic_id"] == topic_id]
    if len(matches) != 1:
        raise ValueError(f"选题 ID {topic_id} 应恰好匹配一条记录，实际 {len(matches)} 条")
    if not output.parent.is_dir():
        raise ValueError(f"输出目录不存在：{output.parent}，请先创建目录")
    row = matches[0]
    text = (
        f'# {row["title"]}\n\n'
        f'- 选题 ID：{topic_id}\n'
        f'- 栏目：{row["series"]}\n'
        f'- 来源：{row["source_type"]} · {row["source_ref"]}\n'
        f'- 观察日期：{row["observed_on"]}\n'
    )
    with output.open("x", encoding="utf-8") as handle:
        handle.write(text)
    print(f"[ok] 已导出 {topic_id} → {output}")


def prepare(
    works: Path,
    output: Path,
    observed_on: str,
    series: str = "配料国标解读",
    source_type: str = "course_sample",
) -> None:
    """把 W2 的选中作品转换为候选导入表；只转换，不做质量判断。"""
    clean_date = _parse_iso_date(observed_on, "日期")
    clean_series = _normalize_text(series)
    clean_source_type = _normalize_text(source_type)
    if not clean_series:
        raise ValueError("栏目名称（--series）不能为空")
    if not clean_source_type:
        raise ValueError("来源类型（--source-type）不能为空")
    records = json.loads(works.read_text(encoding="utf-8-sig"))
    if not isinstance(records, list):
        raise ValueError("W2 输出须是作品列表")
    rows: list[dict[str, str]] = []
    seen: set[str] = set()
    for number, work in enumerate(records, 1):
        if not isinstance(work, dict):
            raise ValueError(f"第 {number} 条不是作品对象")
        for key in ["work_id", "title", "source_ref"]:
            if not isinstance(work.get(key), str) or not work[key].strip():
                raise ValueError(f"第 {number} 条缺少 {key}")
        work_id = _normalize_text(work["work_id"])
        title = _normalize_text(work["title"])
        source_ref = _normalize_text(work["source_ref"])
        if not re.fullmatch(r"[A-Za-z0-9_-]+", work_id):
            raise ValueError("作品 ID 只允许字母、数字、下划线和连字符")
        topic_id = "T-" + work_id
        if topic_id in seen:
            raise ValueError(f"重复作品 ID：{topic_id}")
        seen.add(topic_id)
        rows.append(
            dict(
                zip(
                    FIELDS,
                    [topic_id, title, clean_series, clean_source_type, source_ref, clean_date],
                )
            )
        )
    if not output.parent.is_dir():
        raise ValueError(f"输出目录不存在：{output.parent}，请先创建目录")
    with output.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"[ok] 转换 {len(rows)} 条 → {output}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    convert = commands.add_parser("prepare", help="把 W2 JSON 转成课程候选 CSV")
    convert.add_argument("works", type=Path)
    convert.add_argument("output", type=Path)
    convert.add_argument("--observed-on", required=True)
    convert.add_argument("--series", default="配料国标解读", help="固定栏目名称（可按所选赛道覆盖）")
    convert.add_argument("--source-type", default="course_sample", help="来源类型标记")
    insert = commands.add_parser("add", help="追加新题并去重")
    insert.add_argument("pool", type=Path)
    insert.add_argument("inbox", type=Path)
    select = commands.add_parser("pick", help="导出选中题目")
    select.add_argument("pool", type=Path)
    select.add_argument("topic_id")
    select.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            prepare(
                args.works,
                args.output,
                args.observed_on,
                series=args.series,
                source_type=args.source_type,
            )
        elif args.command == "add":
            add(args.pool, args.inbox)
        else:
            pick(args.pool, args.topic_id, args.output)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"[停] {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
