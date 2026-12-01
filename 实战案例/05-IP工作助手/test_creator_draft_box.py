"""Tests for W11+ semi-auto creator draft box bridge."""

import csv
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import evidence_card
from creator_draft_box import (
    lint_compliance_redlines,
    quote_target,
    real_account_gate,
    stage_draft,
    validate_safe_action_target,
    verify_approved_package,
)
from project import decide, init, read, request_review, workflow


class CreatorDraftBoxTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="cua-draft-box-")
        self.workdir = Path(self.tmp.name) / "run"
        init(self.workdir)
        workflow(self.workdir)

    def tearDown(self):
        self.tmp.cleanup()

    def test_compliance_redline_blocks_medical_and_missing_gb(self):
        with self.assertRaises(ValueError):
            lint_compliance_redlines("这款酱油还能帮全家祛湿排毒，包治百病")
        with self.assertRaises(ValueError):
            lint_compliance_redlines("加微信看舌苔免费开方")
        with self.assertRaises(ValueError):
            lint_compliance_redlines("看配料表前三位就能避坑", require_gb_source=True)
        lint_compliance_redlines(
            "对照 GB/T 18186 发酵酿造酱油国标看配料表前三项，请按个人口味选择。",
            require_gb_source=True,
        )

    def test_fabricated_standard_number_is_blocked(self):
        # AI 常编造“像样”的编号：只要不在课程白名单就拦下，不论是否开启 require_gb。
        with self.assertRaises(ValueError):
            lint_compliance_redlines("依据 GB 99999-2024 配料表规定，这款酱油更好")
        with self.assertRaises(ValueError):
            lint_compliance_redlines("依据 GB 2717-2009 判断", require_gb_source=True)
        lint_compliance_redlines("依据 GB 2717-2018 看氨基酸态氮", require_gb_source=True)

    def test_draft_override_cannot_bypass_approval(self):
        req = request_review(self.workdir, "REVIEW-01")
        decide(self.workdir, "REVIEW-01", "approve", req["hash"])
        with self.assertRaises(ValueError):
            stage_draft(self.workdir, "REVIEW-01", draft_override="没审过的另一段话")

    def test_tampered_item_title_or_topic_cannot_bypass_approval_lock(self):
        req = request_review(self.workdir, "REVIEW-01")
        decide(self.workdir, "REVIEW-01", "approve", req["hash"])
        item_path = self.workdir / "item.json"
        orig_item = read(item_path)
        for field, bad_val in (("title", "审批后偷偷篡改的标题"), ("topic_id", "FAKE-TOPIC")):
            with self.subTest(field=field):
                tampered = dict(orig_item, **{field: bad_val})
                item_path.write_text(json.dumps(tampered, ensure_ascii=False), encoding="utf-8")
                with self.assertRaises(ValueError) as ctx:
                    stage_draft(self.workdir, "REVIEW-01", mode="local-preview")
                self.assertIn("stale approval", str(ctx.exception))
        item_path.write_text(json.dumps(orig_item, ensure_ascii=False), encoding="utf-8")

    def test_real_account_gate_requires_card_and_reading(self):
        text = "对照 GB 2717-2018 看氨基酸态氮。再看配料表首位是不是水。不替任何品牌背书。"
        repo = Path(self.tmp.name)
        (repo / "content").mkdir()
        (repo / "content/shelf.jpg").write_bytes(b"\xff\xd8\xff\xe1" + b"Exif\x00\x00" + bytes(range(256)) * 100)
        (repo / "content/gb.png").write_bytes(b"\x89PNG" + bytes(64))
        cards = repo / "content/week1-cards.csv"
        cards.write_text("observed_on,card_id,title,gb_code,clause,photo,gb_shot,judgement,rejected\n"
                         "2026-12-01,K1,酱油看什么,GB 2717-2018,3.2 理化指标,content/shelf.jpg,content/gb.png,先看氨基酸态氮,不讲功效\n", encoding="utf-8")
        h = "0" * 64
        with self.assertRaises(ValueError):
            real_account_gate(text, h, card_path=None, card_id=None, confirm_quote=None, repo=repo)
        with self.assertRaises(ValueError):
            real_account_gate(text, h, card_path=cards, card_id="K1", confirm_quote="随便写写", repo=repo)
        number, quote = quote_target(text, h)
        anchor = real_account_gate(text, h, card_path=cards, card_id="K1", confirm_quote=quote, repo=repo)
        self.assertEqual(anchor["gb_code"], "GB 2717-2018")
        with self.assertRaises(ValueError):  # 稿件没引用卡上的标准号
            real_account_gate("只看配料表首位。", h, card_path=cards, card_id="K1", confirm_quote="只看配料表首", repo=repo)

    def test_edition_year_mismatch_is_blocked(self):
        repo = Path(self.tmp.name)
        (repo / "content").mkdir(exist_ok=True)
        (repo / "content/shelf.jpg").write_bytes(b"\xff\xd8\xff\xe1" + b"Exif\x00\x00" + bytes(range(256)) * 100)
        (repo / "content/gb.png").write_bytes(b"\x89PNG" + bytes(64))
        cards = repo / "content/week1-cards.csv"
        cards.write_text(
            "observed_on,card_id,title,gb_code,clause,photo,gb_shot,judgement,rejected\n"
            "2026-12-01,K-YEAR,新版标签通则,GB 7718-2025,4.1,content/shelf.jpg,content/gb.png,按2025新版核对,不用旧版\n",
            encoding="utf-8",
        )
        h = "0" * 64
        old_text = "对照 GB 7718-2011 看配料表。"
        _, q_old = quote_target(old_text, h)
        with self.assertRaises(ValueError):
            real_account_gate(old_text, h, card_path=cards, card_id="K-YEAR", confirm_quote=q_old, repo=repo)
        new_text = "对照 GB 7718-2025 看配料表。"
        _, q_new = quote_target(new_text, h)
        anchor = real_account_gate(new_text, h, card_path=cards, card_id="K-YEAR", confirm_quote=q_new, repo=repo)
        self.assertEqual(anchor["gb_code"], "GB 7718-2025")

    def test_three_track_evidence_card_and_anti_bypass(self):
        repo = Path(self.tmp.name)
        (repo / "content").mkdir(exist_ok=True)
        (repo / "content/obj.jpg").write_bytes(b"\xff\xd8\xff\xe1" + b"Exif\x00\x00" + bytes(range(256)) * 100)
        (repo / "content/ref.png").write_bytes(b"\x89PNG" + bytes(64))
        cards = repo / "content/week1-cards.csv"
        rows = [
            ["2026-12-01", "KC", "304钢印", "SPEC:C:304不锈钢牌号", "材质参数", "content/obj.jpg", "content/ref.png", "只看牌号实测", "不做玄学"],
            ["2026-12-01", "KB", "报销单上限", "BIZ:FINANCE:报销单上限", "amount>5000", "content/obj.jpg", "content/ref.png", "超限停下", "不放行"],
            ["2026-12-01", "KFAKE", "夹带假国标", "SPEC:C:GB 99999-2024", "3.1", "content/obj.jpg", "content/ref.png", "假标准", "无"],
        ]
        with cards.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(evidence_card.CARD_HEADER)
            writer.writerows(rows)
        listed = evidence_card.load_whitelist()
        loaded = {c["card_id"]: c for c in evidence_card.read_cards(cards)}
        self.assertEqual(evidence_card.card_problems(loaded["KC"], repo, listed), [])
        self.assertEqual(evidence_card.card_problems(loaded["KB"], repo, listed), [])
        self.assertTrue(evidence_card.card_problems(loaded["KFAKE"], repo, listed))

        h = "0" * 64
        spec_text = "实测杯底304不锈钢牌号，不看虚标文案。"
        _, q_spec = quote_target(spec_text, h)
        anchor = real_account_gate(spec_text, h, card_path=cards, card_id="KC", confirm_quote=q_spec, require_gb=False, repo=repo)
        self.assertEqual(anchor["card_id"], "KC")
        with self.assertRaises(ValueError):
            real_account_gate(spec_text, h, card_path=cards, card_id="KC", confirm_quote=q_spec, require_gb=True, repo=repo)
        biz_text = "检查报销单上限规则。"
        _, q_biz = quote_target(biz_text, h)
        with self.assertRaises(ValueError):
            real_account_gate(biz_text, h, card_path=cards, card_id="KB", confirm_quote=q_biz, repo=repo)

    def test_validate_safe_action_target_blocks_publish(self):
        for bad in ("#publish-btn", "button:has-text('立即发布')", "button.submit-btn", "确认发布"):
            with self.subTest(selector=bad):
                with self.assertRaises(ValueError):
                    validate_safe_action_target(bad)
        validate_safe_action_target("#save-draft")
        validate_safe_action_target("button:has-text('存草稿')")

    def test_verify_approved_package_rejects_unapproved_or_tampered(self):
        req = request_review(self.workdir, "REVIEW-01")
        with self.assertRaises(ValueError):
            verify_approved_package(self.workdir, "REVIEW-01")

        decide(self.workdir, "REVIEW-01", "approve", req["hash"])
        verified = verify_approved_package(self.workdir, "REVIEW-01")
        self.assertEqual(verified["package_hash"], req["hash"])

        pkg = read(self.workdir / "package.json")
        pkg["text"] = "审批后偷偷篡改台词"
        (self.workdir / "package.json").write_text(
            json.dumps(pkg, ensure_ascii=False), encoding="utf-8"
        )
        with self.assertRaises(ValueError):
            verify_approved_package(self.workdir, "REVIEW-01")

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "Playwright not installed")
    def test_stage_draft_local_preview_roundtrip(self):
        pkg = read(self.workdir / "package.json")
        pkg["text"] = "对照 GB/T 18186 酿造酱油执行标准，先看氨基酸态氮与配料表首位。"
        (self.workdir / "package.json").write_text(json.dumps(pkg, ensure_ascii=False), encoding="utf-8")
        req = request_review(self.workdir, "REVIEW-01")
        decide(self.workdir, "REVIEW-01", "approve", req["hash"])
        script = Path(__file__).with_name("creator_draft_box.py")
        # Run Playwright in a subprocess so other isolated evaluator tests never see playwright in sys.modules.
        res = subprocess.run(
            [
                sys.executable,
                str(script),
                "--workdir",
                str(self.workdir),
                "--task",
                "REVIEW-01",
                "--mode",
                "local-preview",
                "--require-gb",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        receipt = json.loads(res.stdout)
        self.assertEqual(receipt["title"], "酱油国标怎么看")
        self.assertTrue(receipt["saved_verified"])
        self.assertFalse(receipt["published"])
        self.assertTrue(receipt["human_publish_required"])
        saved = read(self.workdir / "draft-box-receipt.json")
        self.assertEqual(saved["package_hash"], req["hash"])

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "Playwright not installed")
    def test_contenteditable_and_saved_indicator_guard_in_subprocess(self):
        # 在隔离临时目录与子进程中验证富文本读写及保存回执校验，避免主进程引入 playwright 状态。
        repo = Path(self.tmp.name)
        (repo / "content").mkdir(exist_ok=True)
        (repo / "content/shelf.jpg").write_bytes(b"\xff\xd8\xff\xe1" + b"Exif\x00\x00" + bytes(range(256)) * 100)
        (repo / "content/gb.png").write_bytes(b"\x89PNG" + bytes(64))
        cards = repo / "content/week4-cards.csv"
        cards.write_text(
            "observed_on,card_id,title,gb_code,clause,photo,gb_shot,judgement,rejected\n"
            "2026-12-01,K4,酱油看什么,GB/T 18186-2000,3.2,content/shelf.jpg,content/gb.png,看酿造工艺,不讲功效\n",
            encoding="utf-8",
        )
        pkg = read(self.workdir / "package.json")
        pkg["text"] = "对照 GB/T 18186-2000 看酿造酱油执行标准。不讲任何功效。"
        (self.workdir / "package.json").write_text(json.dumps(pkg, ensure_ascii=False), encoding="utf-8")
        req = request_review(self.workdir, "REVIEW-01")
        decide(self.workdir, "REVIEW-01", "approve", req["hash"])
        _, quote = quote_target(pkg["text"], req["hash"])

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def do_GET(self):
                mode_q = self.path.split("?", 1)[-1] if "?" in self.path else ""
                save_js = (
                    "document.querySelector('#saved-toast').hidden=false;"
                    if "ok=1" in mode_q else ""
                )
                body = (
                    "<!doctype html><meta charset='utf-8'>"
                    "<input id='title' />"
                    "<div id='draft' contenteditable='true'></div>"
                    f"<button id='save-draft' onclick=\"{save_js}\">存草稿</button>"
                    "<div id='saved-toast' hidden>已存入草稿箱</div>"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(body)

        script_dir = str(Path(__file__).resolve().parent)
        profile_dir = repo / "profile"
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            base_url = f"http://127.0.0.1:{server.server_port}"
            try:
                # 复用 stage_draft 的 persistent-profile 路径但把 headless 改 True 以便无头 CI 测试
                runner = (
                    f"import sys, os; sys.path.insert(0, {script_dir!r}); "
                    "import playwright.sync_api as psa, creator_draft_box as c\n"
                    "orig_pw = psa.sync_playwright\n"
                    "class HeadlessWrap:\n"
                    "  def __init__(self): self.ctx = orig_pw()\n"
                    "  def __enter__(self):\n"
                    "    pw = self.ctx.__enter__()\n"
                    "    orig_lpc = pw.chromium.launch_persistent_context\n"
                    "    def lpc(user_data_dir, **kw):\n"
                    "      kw['headless'] = True\n"
                    "      return orig_lpc(user_data_dir, **kw)\n"
                    "    pw.chromium.launch_persistent_context = lpc\n"
                    "    return pw\n"
                    "  def __exit__(self, *a): return self.ctx.__exit__(*a)\n"
                    "psa.sync_playwright = HeadlessWrap\n"
                    "c.stage_draft(sys.argv[1], 'REVIEW-01', mode='persistent-profile', "
                    "profile_dir=sys.argv[2], creator_url=sys.argv[3], saved_selector='#saved-toast', "
                    "require_gb=True, card_path=sys.argv[4], card_id='K4', confirm_quote=sys.argv[5], repo=sys.argv[6])\n"
                )
                # 1. 假保存（点击后无 #saved-toast 提示）必须报错退出
                bad = subprocess.run(
                    [sys.executable, "-c", runner, str(self.workdir), str(profile_dir), f"{base_url}/?ok=0", str(cards), quote, str(repo)],
                    capture_output=True, text=True,
                )
                self.assertNotEqual(bad.returncode, 0)
                self.assertIn("saved indicator", bad.stderr)
                # 2. 真保存（contenteditable 读写回读 + #saved-toast 出现）必须成功
                good = subprocess.run(
                    [sys.executable, "-c", runner, str(self.workdir), str(profile_dir), f"{base_url}/?ok=1", str(cards), quote, str(repo)],
                    capture_output=True, text=True,
                )
                self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
                receipt = read(self.workdir / "draft-box-receipt.json")
                self.assertEqual(receipt["saved_indicator"], "已存入草稿箱")
                self.assertEqual(receipt["draft"], pkg["text"])
            finally:
                server.shutdown()
                t.join()

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "Playwright not installed")
    def test_dom_publish_button_and_ambiguous_save_button_are_blocked(self):
        repo = Path(self.tmp.name)
        (repo / "content").mkdir(exist_ok=True)
        (repo / "content/shelf.jpg").write_bytes(b"\xff\xd8\xff\xe1" + b"Exif\x00\x00" + bytes(range(256)) * 100)
        (repo / "content/gb.png").write_bytes(b"\x89PNG" + bytes(64))
        cards = repo / "content/week4-cards.csv"
        cards.write_text(
            "observed_on,card_id,title,gb_code,clause,photo,gb_shot,judgement,rejected\n"
            "2026-12-01,K4,酱油看什么,GB/T 18186-2000,3.2,content/shelf.jpg,content/gb.png,看酿造工艺,不讲功效\n",
            encoding="utf-8",
        )
        pkg = read(self.workdir / "package.json")
        pkg["text"] = "对照 GB/T 18186-2000 看酿造酱油执行标准。不讲任何功效。"
        (self.workdir / "package.json").write_text(json.dumps(pkg, ensure_ascii=False), encoding="utf-8")
        req = request_review(self.workdir, "REVIEW-PUB")
        decide(self.workdir, "REVIEW-PUB", "approve", req["hash"])
        _, quote = quote_target(pkg["text"], req["hash"])

        clicked_publish = [False]

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                if self.path == "/published":
                    clicked_publish[0] = True
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b"ok")
                    return
                if "dup=1" in self.path:
                    buttons = (
                        "<button class='draft-btn'>存草稿</button>"
                        "<button class='draft-btn'>存草稿</button>"
                    )
                else:
                    buttons = (
                        "<button id='btn-primary' onclick=\"fetch('/published');"
                        "document.querySelector('#saved-toast').hidden=false\">立即发布</button>"
                    )
                body = (
                    "<!doctype html><meta charset='utf-8'>"
                    "<input id='title' />"
                    "<div id='draft' contenteditable='true'></div>"
                    f"{buttons}"
                    "<div id='saved-toast' hidden>已存入草稿箱</div>"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(body)

        script_dir = str(Path(__file__).resolve().parent)
        profile_dir = repo / "profile-pub"
        runner = (
            f"import sys; sys.path.insert(0, {script_dir!r}); "
            "import playwright.sync_api as psa, creator_draft_box as c\n"
            "orig_pw = psa.sync_playwright\n"
            "class HeadlessWrap:\n"
            "  def __init__(self): self.ctx = orig_pw()\n"
            "  def __enter__(self):\n"
            "    pw = self.ctx.__enter__()\n"
            "    orig_lpc = pw.chromium.launch_persistent_context\n"
            "    def lpc(*args, **kw):\n"
            "      kw['headless'] = True\n"
            "      return orig_lpc(*args, **kw)\n"
            "    pw.chromium.launch_persistent_context = lpc\n"
            "    return pw\n"
            "  def __exit__(self, *a): return self.ctx.__exit__(*a)\n"
            "psa.sync_playwright = HeadlessWrap\n"
            "c.stage_draft(sys.argv[1], 'REVIEW-PUB', mode='persistent-profile', "
            "profile_dir=sys.argv[2], creator_url=sys.argv[3], save_selector=sys.argv[4], "
            "saved_selector='#saved-toast', require_gb=True, card_path=sys.argv[5], "
            "card_id='K4', confirm_quote=sys.argv[6], repo=sys.argv[7])\n"
        )
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            base_url = f"http://127.0.0.1:{server.server_port}"
            try:
                # 1. 非关键词选择器 #btn-primary 指向「立即发布」按钮：必须拦在点击之前
                res_pub = subprocess.run(
                    [sys.executable, "-c", runner, str(self.workdir), str(profile_dir), f"{base_url}/", "#btn-primary", str(cards), quote, str(repo)],
                    capture_output=True, text=True,
                )
                self.assertNotEqual(res_pub.returncode, 0)
                self.assertIn("forbidden publish DOM target", res_pub.stderr)
                self.assertFalse(clicked_publish[0], "publish button must never be clicked")

                # 2. 匹配多个保存按钮：必须重名即停，不能用 .first 盲点
                res_dup = subprocess.run(
                    [sys.executable, "-c", runner, str(self.workdir), str(profile_dir), f"{base_url}/?dup=1", ".draft-btn", str(cards), quote, str(repo)],
                    capture_output=True, text=True,
                )
                self.assertNotEqual(res_dup.returncode, 0)
                self.assertIn("ambiguous save button", res_dup.stderr)
            finally:
                server.shutdown()
                t.join()


if __name__ == "__main__":
    unittest.main(verbosity=2)
