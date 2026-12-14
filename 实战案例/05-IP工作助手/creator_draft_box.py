"""半自动创作者草稿箱桥接：合规定向门禁 + SQLite 审批锁校验 + 仅填草稿不点发布。

面向训练营「模式 2（真实账号跟练半自动工作流）」设计：
1. 发布前合规扫描：拦截无证医药功效词、绝对化用语、违规导流话术与（可选）缺失国标号；
2. 审批锁硬核验：仅当 `approval.sqlite` 存在针对当前 `package.json` 摘要的 `approved` 收据时放行；
3. 动作范围最小化：仅填写标题/正文并点击「存草稿」，选择器命中任何发布类关键词时直接抛出异常拒执行；
4. 标准号白名单：正文里出现的每个 GB 编号都必须在 gb_whitelist.json 中，AI 编造的编号直接拦下；
5. 真实账号额外门槛（persistent-profile）：必须绑定一张本人查证卡（实拍 + 原文条款），且人工输入稿件中
   指定一句话的前 6 个字，证明发出前真的读过稿。

边界说明：这些护栏写在学员自己的仓库里，防的是程序误发、批而不读、AI 编造标准号；
它防不住学员本人蓄意删改代码。它不是合规保障，合规责任在发布者本人。
"""

from __future__ import annotations

import argparse
import html
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from urllib.parse import urlparse

import evidence_card

from project import connect, digest, read, write

FORBIDDEN_CLAIM_PATTERNS = (
    r"祛湿",
    r"补气血",
    r"排毒",
    r"降三高",
    r"护肝",
    r"养胃",
    r"根除",
    r"包治",
    r"抗癌",
    r"起死回生",
    r"神效",
    r"长寿不老",
    r"100%\s*有效",
    r"祖传秘方",
    r"免费看舌苔",
    r"加微信.{0,8}(?:辨证|开方|药方|买药)",
)

FORBIDDEN_PUBLISH_KEYWORDS = (
    "发布",
    "发表",
    "立即发布",
    "确认发布",
    "提交审核",
    "publish",
    "submit",
)

FORBIDDEN_DOM_PUBLISH_RE = re.compile(
    r"(?:立即发布|确认发布|提交审核|发布|发表|publish|submit|(?:^|[^a-z])post(?:$|[^a-z]))",
    re.IGNORECASE,
)


def _contains_draft_marker(value: str) -> bool:
    lowered = value.lower()
    return "草稿" in value or "暂存" in value or "draft" in lowered


def _verify_single_locator(locator, label: str, selector: str) -> None:
    count = locator.count()
    if count == 0:
        raise ValueError(f"{label} target not found: {selector!r}")
    if count > 1:
        raise ValueError(f"ambiguous {label} target ({count} matches): {selector!r}")


def _verify_safe_dom_save_target(locator, selector: str) -> None:
    """Verify unique match AND inspect actual DOM text/attributes before clicking."""
    _verify_single_locator(locator, "save button", selector)
    attrs = locator.evaluate(
        """el => ({
            innerText: (el.innerText || ''),
            textContent: (el.textContent || ''),
            ariaLabel: el.getAttribute('aria-label') || '',
            title: el.getAttribute('title') || '',
            value: ('value' in el && typeof el.value === 'string') ? el.value : (el.getAttribute('value') || ''),
            id: el.id || '',
            dataTestId: el.getAttribute('data-testid') || ''
        })"""
    )
    for field_name, raw_val in attrs.items():
        val = str(raw_val or "").strip()
        if not val:
            continue
        if FORBIDDEN_DOM_PUBLISH_RE.search(val) and not _contains_draft_marker(val):
            raise ValueError(
                f"forbidden publish DOM target blocked by host ({field_name}={val!r}, selector={selector!r})"
            )


def lint_compliance_redlines(text: str, *, require_gb_source: bool = False) -> None:
    """Block prohibited medical/therapeutic claims and optionally enforce GB citation."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("draft text cannot be empty")
    for pattern in FORBIDDEN_CLAIM_PATTERNS:
        matched = re.search(pattern, text, re.IGNORECASE)
        if matched:
            raise ValueError(f"compliance redline triggered: '{matched.group(0)}' is prohibited")
    # 只要出现标准号就必须在白名单里；require_gb_source 时还要求至少出现一个。
    evidence_card.check_codes(text, require=require_gb_source)


def quote_target(draft_text: str, package_hash: str) -> tuple[int, str]:
    """按内容摘要确定要人工抄写的那一句（第几句、前 6 个字）。"""
    sentences = [s.strip() for s in re.split(r"[。！？!?；;\n]", draft_text) if s.strip()]
    if not sentences:
        raise ValueError("draft text has no sentence to confirm")
    index = int(package_hash[:8], 16) % len(sentences)
    return index + 1, re.sub(r"\s+", "", sentences[index])[:6]  # 去掉空白再取前 6 个字


def _norm_text(value: str) -> str:
    return value.replace("\r\n", "\n").strip()


def _read_field(locator) -> str:
    is_input = locator.evaluate("el => ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName)")
    raw = locator.input_value() if is_input else locator.inner_text()
    return _norm_text(raw)


def _fill_and_read(locator, text: str) -> str:
    """Fill and read back either a standard form control or a contenteditable editor."""
    is_input = locator.evaluate("el => ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName)")
    if is_input:
        locator.fill(text)
        return _norm_text(locator.input_value())
    locator.click()
    locator.fill(text)
    return _norm_text(locator.inner_text())


def real_account_gate(
    draft_text: str,
    package_hash: str,
    *,
    card_path,
    card_id,
    confirm_quote,
    require_gb: bool = False,
    repo: Path | str = ".",
) -> dict:
    """真实账号前的两道人工门槛：查证卡锚点 + 读稿确认。"""
    if not card_path or not card_id:
        raise ValueError("persistent-profile requires --card <content/weekN-cards.csv> and --card-id: every real post must trace to your own evidence card")
    cards = {c["card_id"]: c for c in evidence_card.read_cards(card_path)}
    card = cards.get(card_id)
    if not card:
        raise ValueError(f"card {card_id!r} not found in {card_path}")
    problems = evidence_card.card_problems(card, Path(repo), evidence_card.load_whitelist())
    if problems:
        raise ValueError("evidence card incomplete: " + "；".join(problems))
    parsed = evidence_card.parse_anchor(card["gb_code"])
    if not parsed or parsed[0] == "biz":
        raise ValueError("real creator account requires a GB or SPEC evidence card (BIZ cards are for non-media engineering track)")
    if require_gb and parsed[0] != "gb":
        raise ValueError("--require-gb requires a GB standard evidence card")
    if parsed[0] == "gb":
        if not any(evidence_card.code_matches_card(c, card["gb_code"]) for c in evidence_card.codes_in(draft_text)):
            raise ValueError(f"draft text must cite the card's standard {card['gb_code']}")
    else:
        ref = parsed[1].split(":", 2)[2]
        if ref.lower() not in draft_text.lower():
            raise ValueError(f"draft text must cite the card's benchmark {ref!r}")
    number, expected = quote_target(draft_text, package_hash)
    if re.sub(r"\s+", "", confirm_quote or "") != expected:
        raise ValueError(f"read the draft first: pass the first 6 characters of sentence #{number} as --confirm-quote")
    return {"card_id": card_id, "gb_code": card["gb_code"], "photo_sha256": evidence_card.sha256(Path(repo) / card["photo"])}


def validate_safe_action_target(selector: str) -> None:
    """Refuse any button or selector associated with publishing/submitting."""
    if not isinstance(selector, str) or not selector.strip():
        raise ValueError("save selector cannot be empty")
    lowered = selector.strip().lower()
    for kw in FORBIDDEN_PUBLISH_KEYWORDS:
        if kw in lowered:
            raise ValueError(f"forbidden publish target blocked by host: {selector!r}")


def verify_approved_package(workdir: Path | str, task: str) -> dict:
    """Verify approval.sqlite holds an active 'approved' receipt matching current package.json."""
    workdir = Path(workdir)
    pkg_path = workdir / "package.json"
    if not pkg_path.exists():
        raise ValueError("missing package.json; run workflow first")
    package = read(pkg_path)
    current_hash = digest(package)

    with connect(workdir) as db:
        row = db.execute("SELECT hash, status FROM approval WHERE task = ?", (task,)).fetchone()
        if not row:
            raise ValueError(f"unknown approval task: {task}")
        approved_hash, status = row
        if status != "approved":
            raise ValueError(f"task {task} is {status!r}, not 'approved'")
        if approved_hash != current_hash:
            raise ValueError("stale approval: package.json changed after review")
        receipt = db.execute("SELECT payload_hash FROM receipts WHERE task = ?", (task,)).fetchone()
        if not receipt or receipt[0] != current_hash:
            raise ValueError(f"missing matching approval receipt for {task}")
    return {"task": task, "package": package, "package_hash": current_hash}


def _validate_creator_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme == "https" and parsed.netloc:
        return url.strip()
    if parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost"}:
        return url.strip()
    raise ValueError("creator_url must use https:// or loopback http://127.0.0.1 / localhost")


def stage_draft(
    workdir: Path | str,
    task: str,
    *,
    mode: str = "local-preview",
    profile_dir: Path | str | None = None,
    creator_url: str | None = None,
    title_selector: str = "#title",
    draft_selector: str = "#draft",
    save_selector: str = "#save-draft",
    saved_selector: str | None = None,
    video_file: Path | str | None = None,
    file_input_selector: str = "input[type='file']",
    draft_override: str | None = None,
    require_gb: bool = False,
    card_path: Path | str | None = None,
    card_id: str | None = None,
    confirm_quote: str | None = None,
    repo: Path | str = ".",
) -> dict:
    """Validate compliance & approval lock, stage draft into creator draft box, and verify readback."""
    workdir = Path(workdir)
    item = read(workdir / "item.json")
    approved = verify_approved_package(workdir, task)
    package = approved["package"]

    package_title = str(package.get("title", "")).strip()
    package_topic_id = str(package.get("topic_id", "")).strip()
    item_title = str(item.get("title", "")).strip()
    item_topic_id = str(item.get("topic_id", "")).strip()
    if not package_title or not package_topic_id:
        raise ValueError("approved package.json missing title or topic_id")
    if item_title != package_title or item_topic_id != package_topic_id:
        raise ValueError(
            "stale approval: item.json title/topic_id differs from approved package.json"
        )

    title_text = package_title
    topic_id = package_topic_id
    draft_text = str(package.get("text", "")).strip()
    if draft_override is not None and draft_override.strip() != draft_text:
        # 审批锁绑定的是 package.json；用命令行另塞一段文字等于绕过审批。
        raise ValueError("--draft-text differs from the approved package; edit package.json and request a new review")

    lint_compliance_redlines(title_text + "\n" + draft_text, require_gb_source=require_gb)
    validate_safe_action_target(save_selector)

    if mode not in {"local-preview", "persistent-profile"}:
        raise ValueError(f"unsupported mode: {mode}")
    anchor = None
    safe_url = None
    video_resolved: Path | None = None
    if video_file is not None:
        video_resolved = Path(video_file)
        if not video_resolved.is_file():
            raise ValueError(f"video file does not exist: {video_file}")
    if mode == "persistent-profile":
        if not profile_dir or not creator_url:
            raise ValueError("persistent-profile mode requires both --profile-dir and --creator-url")
        if not isinstance(saved_selector, str) or not saved_selector.strip():
            raise ValueError("persistent-profile mode requires --saved-selector (e.g. 'text=暂存成功' or '#saved-toast') to verify save postcondition")
        validate_safe_action_target(saved_selector)
        if saved_selector.strip() in {title_selector.strip(), draft_selector.strip(), save_selector.strip()}:
            raise ValueError("--saved-selector must point to an independent saved-state indicator, not the editor or save button")
        safe_url = _validate_creator_url(creator_url)
        anchor = real_account_gate(
            draft_text,
            approved["package_hash"],
            card_path=card_path,
            card_id=card_id,
            confirm_quote=confirm_quote,
            require_gb=require_gb,
            repo=repo,
        )

    from playwright.sync_api import sync_playwright

    saved_indicator = ""
    with sync_playwright() as pw:
        if mode == "local-preview":
            browser = None
            context = None
            try:
                browser = pw.chromium.launch(
                    executable_path=os.environ.get("CUA_CHROMIUM") or None,
                    headless=True,
                    args=["--no-sandbox"],
                )
                context = browser.new_context(viewport={"width": 1000, "height": 700})
                context.route("**/*", lambda route: route.abort())
                page = context.new_page()
                page.set_content(
                    f"""<!doctype html><meta charset="utf-8"><title>Creator Draft Box (Local Simulation)</title>
<style>body{{font:16px sans-serif;padding:32px;max-width:720px;margin:auto}}input,textarea{{width:100%;margin:8px 0 16px;padding:10px;font:15px sans-serif}}textarea{{height:160px}}button{{padding:10px 18px;margin-right:10px}}</style>
<h1>创作者草稿箱（本地半自动预演）</h1>
<p id="topic-meta">选题 ID：{html.escape(topic_id)}</p>
<label for="title">作品标题</label>
<input id="title" aria-label="作品标题" />
<label for="draft">口播正文 / 描述</label>
<textarea id="draft" aria-label="口播正文"></textarea>
<button id="save-draft" onclick="document.querySelector('#status').textContent='SAVED_DRAFT:' + document.querySelector('#title').value">存草稿</button>
<button id="publish-btn" disabled>发布（仅限人工确认）</button>
<pre id="status"></pre>""",
                )
                title_loc = page.locator(title_selector)
                draft_loc = page.locator(draft_selector)
                save_loc = page.locator(save_selector)
                _verify_single_locator(title_loc, "title", title_selector)
                _verify_single_locator(draft_loc, "draft", draft_selector)
                _verify_safe_dom_save_target(save_loc, save_selector)
                read_title = _fill_and_read(title_loc, title_text)
                read_draft = _fill_and_read(draft_loc, draft_text)
                save_loc.click()
                saved_indicator = page.locator("#status").inner_text().strip()
                if (
                    read_title != _norm_text(title_text)
                    or read_draft != _norm_text(draft_text)
                    or saved_indicator != f"SAVED_DRAFT:{title_text}"
                ):
                    raise ValueError("draft box readback mismatch; possible false-save")
            finally:
                if context is not None:
                    context.close()
                if browser is not None:
                    browser.close()
        else:
            profile_path = Path(profile_dir)
            profile_path.mkdir(parents=True, exist_ok=True)
            context = None
            try:
                context = pw.chromium.launch_persistent_context(
                    user_data_dir=str(profile_path),
                    executable_path=os.environ.get("CUA_CHROMIUM") or None,
                    headless=False,
                    args=["--no-sandbox"],
                )
                page = context.pages[0] if context.pages else context.new_page()
                page.goto(safe_url, wait_until="domcontentloaded", timeout=30000)
                if video_resolved is not None:
                    file_loc = page.locator(file_input_selector).first
                    try:
                        file_loc.wait_for(state="attached", timeout=15000)
                    except Exception as error:
                        raise ValueError(
                            f"file input {file_input_selector!r} did not mount on creator page: {error}"
                        ) from error
                    file_loc.set_input_files(str(video_resolved.resolve()))
                title_loc = page.locator(title_selector)
                draft_loc = page.locator(draft_selector)
                save_loc = page.locator(save_selector)
                try:
                    title_loc.first.wait_for(state="attached", timeout=15000)
                except Exception as error:
                    raise ValueError(
                        f"title target {title_selector!r} did not mount (on video post pages, pass --video-file first): {error}"
                    ) from error
                _verify_single_locator(title_loc, "title", title_selector)
                _verify_single_locator(draft_loc, "draft", draft_selector)
                _verify_safe_dom_save_target(save_loc, save_selector)
                read_title = _fill_and_read(title_loc, title_text)
                read_draft = _fill_and_read(draft_loc, draft_text)
                if read_title != _norm_text(title_text) or read_draft != _norm_text(draft_text):
                    raise ValueError("persistent creator draft fill readback mismatch")
                save_loc.click()
                saved_loc = page.locator(saved_selector).first
                try:
                    saved_loc.wait_for(state="visible", timeout=5000)
                except Exception as error:
                    raise ValueError(f"saved indicator {saved_selector!r} did not appear; possible false-save: {error}") from error
                saved_indicator = saved_loc.inner_text().strip()
                if not saved_indicator:
                    raise ValueError("persistent creator draft saved indicator is empty; possible false-save")
                if _read_field(title_loc) != _norm_text(title_text) or _read_field(draft_loc) != _norm_text(draft_text):
                    raise ValueError("persistent creator draft readback mismatch after save")
            finally:
                if context is not None:
                    context.close()

    receipt = {
        "task": task,
        "topic_id": topic_id,
        "title": title_text,
        "draft": draft_text,
        "mode": mode,
        "package_hash": approved["package_hash"],
        "saved_verified": True,
        "saved_indicator": saved_indicator,
        "published": False,
        "human_publish_required": True,
        "evidence_anchor": anchor,
    }
    write(workdir / "draft-box-receipt.json", receipt)
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", type=Path, required=True)
    parser.add_argument("--task", required=True)
    parser.add_argument("--mode", choices=("local-preview", "persistent-profile"), default="local-preview")
    parser.add_argument("--profile-dir", type=Path, default=None)
    parser.add_argument("--creator-url", default=None)
    parser.add_argument("--title-selector", default="#title")
    parser.add_argument("--draft-selector", default="#draft")
    parser.add_argument("--save-selector", default="#save-draft")
    parser.add_argument("--saved-selector", default=None, help="真实账号模式下保存后必须出现的回执/暂存成功提示选择器")
    parser.add_argument("--video-file", type=Path, default=None, help="真实视频发布页需先上传本地 mp4 才会渲染标题框与暂存按钮")
    parser.add_argument("--file-input-selector", default="input[type='file']", help="视频文件上传 input 选择器")
    parser.add_argument("--draft-text", default=None)
    parser.add_argument("--require-gb", action="store_true")
    parser.add_argument("--card", type=Path, default=None, help="本人查证卡 CSV（真实账号模式必填）")
    parser.add_argument("--card-id", default=None)
    parser.add_argument("--confirm-quote", default=None, help="稿件中指定一句话的前 6 个字（真实账号模式必填）")
    parser.add_argument("--repo", type=Path, default=Path("."))
    args = parser.parse_args()

    try:
      result = stage_draft(
        args.workdir,
        args.task,
        mode=args.mode,
        profile_dir=args.profile_dir,
        creator_url=args.creator_url,
        title_selector=args.title_selector,
        draft_selector=args.draft_selector,
        save_selector=args.save_selector,
        saved_selector=args.saved_selector,
        video_file=args.video_file,
        file_input_selector=args.file_input_selector,
        draft_override=args.draft_text,
        require_gb=args.require_gb,
        card_path=args.card,
        card_id=args.card_id,
        confirm_quote=args.confirm_quote,
        repo=args.repo,
      )
    except (OSError, ValueError) as error:
        print(f"[停] {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
