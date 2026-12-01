"""查证助手（线 B）：用同一套 Computer Use 能力做“查得真”，而不是“出得快”。

    检索标准 → 定位条款 → 回读核对 → 截图留证 → 对照本人转写的配料表 → 组装查证卡

和 IP 工作助手（线 A：选题 → 稿件 → 审批 → 草稿箱）共用浏览器、白名单、停止条件与人工节点。
两条线都保留，学员按自己的目标选；线 A 的真实账号模式要求绑定线 B 产出的查证卡。

    # 离线练习（模拟检索平台，条款为占位文本）
    python verify_assistant.py lookup --workdir outputs/verify-run --gb-code "GB 2717-2018" --clause 3.2 --label label.txt
    # 真实查证（打开官方平台；人工定位条款，工具负责截图与记录）
    python verify_assistant.py lookup --workdir outputs/verify-real --gb-code "GB 2717-2018" --clause 3.2 --label label.txt \\
        --mode real --platform-url https://官方平台地址 --profile-dir ~/.cua-verify-profile
    # 组卡：判断与拒绝必须由人填写，工具只校验与落盘
    python verify_assistant.py card --workdir outputs/verify-run --cards content/week1-cards.csv --card-id K1-1 \\
        --title "酱油先看什么" --photo content/photos/k1-1.jpg --judgement "..." --rejected "..."

机器负责：检索、定位、回读、截图、拆配料表、格式与白名单校验。
人负责：拍照、在真实平台确认条款、做判断、决定拒绝什么。工具不会替你写判断。
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import evidence_card
from project import write

LAB = Path(__file__).with_name("verify_lab_standards.json")


def split_ingredients(label_text: str) -> list[str]:
    """把本人转写的配料表拆成有序列表（顺位就是信息）。"""
    body = re.sub(r"^\s*配料(表)?\s*[:：]", "", label_text.strip())
    return [x.strip(" 。.") for x in re.split(r"[、，,；;\n]", body) if x.strip(" 。.")]


def _lab_page(code: str, scenario: str) -> str:
    data = json.loads(LAB.read_text(encoding="utf-8"))["standards"]
    rows = [s for s in data if s["code"] == code or ("-" not in code.split(" ", 1)[1] and s["code"].split("-")[0] == code)]
    if scenario == "duplicate" and rows:
        rows = rows + [dict(rows[0], title=rows[0]["title"] + "（另一版本）")]
    if scenario == "missing":
        rows = []
    results = "".join(
        f'<li><a href="#" data-code="{html.escape(s["code"])}" data-idx="{i}">{html.escape(s["code"])} {html.escape(s["title"])}</a></li>'
        for i, s in enumerate(rows))
    details = "".join(
        f'<section class="detail" data-idx="{i}" hidden><h2 id="std-code-{i}">{html.escape(s["code"])}</h2>'
        + "".join(f'<p class="clause" data-no="{html.escape(no)}"><b>{html.escape(no)}</b> {html.escape(text)}</p>' for no, text in s["clauses"].items())
        + "</section>" for i, s in enumerate(rows))
    return f'''<!doctype html><meta charset="utf-8"><title>标准检索（课程模拟）</title>
<style>body{{font:16px sans-serif;padding:32px;max-width:760px}}.clause{{padding:8px;border-left:4px solid #888}}</style>
<h1>标准检索平台（课程模拟，非官方）</h1>
<label for="q">标准号</label><input id="q" aria-label="标准号"><button id="go">检索</button>
<ul id="results" hidden>{results}</ul>{details}
<script>
document.querySelector('#go').onclick=()=>{{document.querySelector('#results').hidden=false}};
document.querySelectorAll('#results a').forEach(a=>a.onclick=(e)=>{{e.preventDefault();
 document.querySelectorAll('.detail').forEach(d=>d.hidden=d.dataset.idx!==a.dataset.idx)}});
</script>'''


def lookup_local(page, code: str, clause: str, shot: Path, scenario: str) -> dict:
    page.set_content(_lab_page(code, scenario))
    page.get_by_role("textbox", name="标准号", exact=True).fill(code)
    if page.locator("#q").input_value() != code:
        raise ValueError("verification failed: search box readback mismatch")
    page.locator("#go").click()
    hits = page.locator("#results a", has_text=code)
    if hits.count() == 0:
        raise ValueError(f"stop: {code} not found on platform; do not cite it")
    if hits.count() > 1:
        raise ValueError(f"stop: {hits.count()} results for {code}; ambiguous, confirm the edition by hand")
    hits.first.click()
    detail = page.locator("section.detail:not([hidden])")
    shown_code = detail.locator("h2").inner_text().strip()
    if shown_code != code:
        raise ValueError(f"stop: opened {shown_code}, expected {code}")
    safe_clause = clause.replace("\\", "\\\\").replace('"', '\\"')
    target = detail.locator(f'.clause[data-no="{safe_clause}"]')
    if target.count() != 1:
        raise ValueError(f"stop: clause {clause} not found in {code}")
    text = target.inner_text().strip()
    if not text:
        raise ValueError("stop: clause text empty")
    target.screenshot(path=str(shot))
    return {"source": "course_simulation", "clause_text": text, "note": "模拟文本，不能作为查证结论"}


def lookup_real(page, platform_url: str, code: str, clause: str, shot: Path) -> dict:
    parsed = urlparse(platform_url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("--platform-url must be https://")
    page.goto(platform_url, wait_until="domcontentloaded")
    print(f"请在打开的浏览器里人工检索 {code}，翻到条款 {clause}，让条款出现在屏幕上。")
    print("遇到验证码或登录：人工完成；工具不会替你处理。完成后回到终端按回车。")
    input()
    page.screenshot(path=str(shot), full_page=False)
    return {"source": "official_platform_human_located", "url": page.url, "clause_text": None,
            "note": "条款由人工定位；截图为证据，结论仍需本人判断"}


def lookup(workdir: Path, code: str, clause: str, label: Path, mode: str, scenario: str,
           platform_url: str | None, profile_dir: Path | None) -> dict:
    listed = evidence_card.load_whitelist()
    norm_code = evidence_card.normalize(code)
    if not norm_code or not evidence_card.is_listed(norm_code, listed):
        raise ValueError(f"stop: {code} not in course whitelist; verify officially and ask the instructor to add it")
    if mode == "local" and "-" not in norm_code.split(" ", 1)[1]:
        lab_data = json.loads(LAB.read_text(encoding="utf-8"))["standards"]
        matches = [s["code"] for s in lab_data if s["code"].split("-")[0] == norm_code]
        if len(matches) == 1:
            norm_code = matches[0]
    ingredients = split_ingredients(label.read_text(encoding="utf-8"))
    if not ingredients:
        raise ValueError("stop: label transcription is empty; type the ingredient list from your own photo")
    workdir.mkdir(parents=True, exist_ok=True)
    shot = workdir / "gb_shot.png"
    if shot.exists():
        raise ValueError("stop: gb_shot.png exists; use a new workdir so evidence is never overwritten")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        if mode == "real":
            if not platform_url or not profile_dir:
                raise ValueError("real mode needs --platform-url and --profile-dir")
            profile_path = Path(profile_dir)
            profile_path.mkdir(parents=True, exist_ok=True)
            context = None
            try:
                context = pw.chromium.launch_persistent_context(
                    str(profile_path),
                    headless=False,
                    args=["--no-sandbox"],
                    executable_path=os.environ.get("CUA_CHROMIUM") or None,
                )
                page = context.pages[0] if context.pages else context.new_page()
                found = lookup_real(page, platform_url, norm_code, clause, shot)
            finally:
                if context is not None:
                    context.close()
        else:
            browser = None
            context = None
            try:
                browser = pw.chromium.launch(
                    headless=True,
                    args=["--no-sandbox"],
                    executable_path=os.environ.get("CUA_CHROMIUM") or None,
                )
                context = browser.new_context(viewport={"width": 900, "height": 700})
                context.route("**/*", lambda route: route.abort())
                found = lookup_local(context.new_page(), norm_code, clause, shot, scenario)
            finally:
                if context is not None:
                    context.close()
                if browser is not None:
                    browser.close()
    record = {"status": "needs_human_judgement", "gb_code": norm_code, "clause": clause, "mode": mode,
              "gb_shot": str(shot), "label_ingredients": ingredients, "label_first": ingredients[0],
              "checked_at": time.strftime("%Y-%m-%d %H:%M:%S"), **found}
    write(workdir / "lookup.json", record)
    return record


def assemble(workdir: Path, cards: Path, card_id: str, title: str, photo: str, judgement: str, rejected: str,
             observed_on: str | None, repo: Path) -> dict:
    record = json.loads((workdir / "lookup.json").read_text(encoding="utf-8"))
    if record.get("source") == "course_simulation":
        print("[提示] 本次条款来自课程模拟平台，只能用于练习；正式查证卡请用 --mode real 的截图。", file=sys.stderr)
    shot_rel = Path(os.path.relpath(Path(record["gb_shot"]).resolve(), repo.resolve())).as_posix()
    card = {"observed_on": observed_on or time.strftime("%Y-%m-%d"), "card_id": card_id, "title": title,
            "gb_code": record["gb_code"], "clause": record["clause"], "photo": photo, "gb_shot": shot_rel,
            "judgement": judgement, "rejected": rejected}
    problems = evidence_card.card_problems(card, repo, evidence_card.load_whitelist())
    if problems:
        raise ValueError("card not saved: " + "；".join(problems))
    existing = evidence_card.read_cards(cards) if cards.exists() else []
    if any(c["card_id"] == card_id for c in existing):
        raise ValueError(f"card {card_id} already exists; card ids are never reused")
    cards.parent.mkdir(parents=True, exist_ok=True)
    new_file = not cards.exists() or cards.stat().st_size == 0
    with cards.open("a", encoding="utf-8-sig" if new_file else "utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=evidence_card.CARD_HEADER)
        if new_file:
            writer.writeheader()
        writer.writerow(card)
    return {"status": "card_saved", **card}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    a = sub.add_parser("lookup")
    a.add_argument("--workdir", type=Path, required=True)
    a.add_argument("--gb-code", required=True)
    a.add_argument("--clause", required=True)
    a.add_argument("--label", type=Path, required=True, help="本人从实拍照片转写的配料表文本")
    a.add_argument("--mode", choices=["local", "real"], default="local")
    a.add_argument("--scenario", choices=["normal", "duplicate", "missing"], default="normal")
    a.add_argument("--platform-url")
    a.add_argument("--profile-dir", type=Path)
    b = sub.add_parser("card")
    b.add_argument("--workdir", type=Path, required=True)
    b.add_argument("--cards", type=Path, required=True)
    b.add_argument("--card-id", required=True)
    b.add_argument("--title", required=True)
    b.add_argument("--photo", required=True, help="仓库内的本人实拍路径")
    b.add_argument("--judgement", required=True, help="你的判断（必须本人写）")
    b.add_argument("--rejected", required=True, help="你拒绝了什么（必须本人写）")
    b.add_argument("--observed-on")
    b.add_argument("--repo", type=Path, default=Path("."))
    args = parser.parse_args()
    try:
        if args.command == "lookup":
            result = lookup(args.workdir, args.gb_code, args.clause, args.label, args.mode, args.scenario,
                            args.platform_url, args.profile_dir)
        else:
            result = assemble(args.workdir, args.cards, args.card_id, args.title, args.photo,
                              args.judgement, args.rejected, args.observed_on, args.repo)
    except (OSError, ValueError) as error:
        print(f"[停] {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
