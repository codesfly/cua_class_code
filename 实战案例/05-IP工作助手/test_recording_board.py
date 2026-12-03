"""Tests for the Douyin screen-recording teleprompter board generator."""

import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import evidence_card
import recording_board


def _write_fake_photos(repo: Path) -> tuple[str, str]:
    content = repo / "content/photos"
    content.mkdir(parents=True, exist_ok=True)
    photo = content / "shelf.jpg"
    shot = content / "gb.png"
    photo.write_bytes(b"\xff\xd8\xff\xe1" + b"Exif\x00\x00" + bytes(range(250)) * 90)
    shot.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(120))
    return "content/photos/shelf.jpg", "content/photos/gb.png"


def _write_cards_csv(csv_path: Path, rows: list[list[str]]) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(evidence_card.CARD_HEADER)
        writer.writerows(rows)


class RecordingBoardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="cua-rec-board-")
        self.repo = Path(self.tmp.name)
        self.script_cli = Path(__file__).with_name("recording_board.py")

    def tearDown(self):
        self.tmp.cleanup()

    def test_demo_renders_both_9_16_and_16_9(self):
        for ratio, expected_cls in (("9:16", "ratio-9-16"), ("16:9", "ratio-16-9")):
            out = self.repo / f"demo-{ratio.replace(':', '-')}.html"
            res = subprocess.run(
                [sys.executable, str(self.script_cli), "--demo", "--ratio", ratio, "--output", str(out)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            meta = json.loads(res.stdout)
            self.assertEqual(meta["ratio"], ratio)
            self.assertEqual(meta["acts"], 4)
            html_text = out.read_text(encoding="utf-8")
            self.assertIn(expected_cls, html_text)
            self.assertIn("GB/T 18186", html_text)
            self.assertIn("cua_recording_prompter", html_text)

    def test_valid_gb_and_spec_cards_embed_inline_images_with_4_acts(self):
        photo_rel, shot_rel = _write_fake_photos(self.repo)
        cards = self.repo / "content/week1-cards.csv"
        _write_cards_csv(
            cards,
            [
                [
                    "2026-12-01",
                    "K1-1",
                    "酱油先看哪行标准号",
                    "GB 2717-2018",
                    "3.2 氨基酸态氮",
                    photo_rel,
                    shot_rel,
                    "对照 GB 2717-2018 先看配料前三位和指标",
                    "不讲医疗功效",
                ],
                [
                    "2026-12-01",
                    "KA-1",
                    "自动化跑完回读一次多稳",
                    "SPEC:A:OpenAI-Tool-Calls-Spec",
                    "tool-call roundtrip",
                    photo_rel,
                    shot_rel,
                    "跑完必须回读页面实值",
                    "不写黑盒脚本",
                ],
            ],
        )

        # 1) GB 卡 + 自定义 4 幕口播稿
        custom_script = self.repo / "script_gb.txt"
        custom_script.write_text(
            "超市买酱油正面写得再花哨，翻到背面第一件事就是找标准号。\n\n"
            "先拍瓶背配料顺位，排第一位是水还是大豆一眼就能看清。\n\n"
            "对照 GB 2717-2018 和酿造指标核实，不必为了宣传词多交一倍价钱。\n\n"
            "当看到配料表排着一串复配添加剂时直接放下，不谈任何治病功效，清单看置顶评论。",
            encoding="utf-8",
        )
        out_gb = self.repo / "outputs/gb-board.html"
        res_gb = subprocess.run(
            [
                sys.executable,
                str(self.script_cli),
                "--card",
                str(cards),
                "--card-id",
                "K1-1",
                "--script",
                str(custom_script),
                "--output",
                str(out_gb),
                "--repo",
                str(self.repo),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(res_gb.returncode, 0, res_gb.stdout + res_gb.stderr)
        gb_html = out_gb.read_text(encoding="utf-8")
        self.assertIn("data:image/jpeg;base64,", gb_html)
        self.assertIn("data:image/png;base64,", gb_html)
        self.assertIn("翻到背面第一件事就是找标准号", gb_html)
        self.assertEqual(gb_html.count('class="scene-card'), 4)

        # 2) SPEC:A 卡免传 --script，自动生成 4 幕口播骨架
        out_spec = self.repo / "outputs/spec-board.html"
        res_spec = subprocess.run(
            [
                sys.executable,
                str(self.script_cli),
                "--card",
                str(cards),
                "--card-id",
                "KA-1",
                "--ratio",
                "16:9",
                "--output",
                str(out_spec),
                "--repo",
                str(self.repo),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(res_spec.returncode, 0, res_spec.stdout + res_spec.stderr)
        spec_html = out_spec.read_text(encoding="utf-8")
        self.assertIn("OpenAI-Tool-Calls-Spec", spec_html)
        self.assertIn("ratio-16-9", spec_html)
        self.assertEqual(spec_html.count('class="scene-card'), 4)

    def test_biz_card_is_blocked_with_nonzero_exit(self):
        photo_rel, shot_rel = _write_fake_photos(self.repo)
        cards = self.repo / "content/week1-cards.csv"
        _write_cards_csv(
            cards,
            [
                [
                    "2026-12-01",
                    "KBIZ-1",
                    "报销单上限规则",
                    "BIZ:FINANCE:报销单上限",
                    "amount>5000",
                    photo_rel,
                    shot_rel,
                    "超限转人工审批",
                    "不自动放行",
                ]
            ],
        )
        out = self.repo / "outputs/biz-board.html"
        res = subprocess.run(
            [
                sys.executable,
                str(self.script_cli),
                "--card",
                str(cards),
                "--card-id",
                "KBIZ-1",
                "--output",
                str(out),
                "--repo",
                str(self.repo),
            ],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(res.returncode, 0)
        self.assertFalse(out.exists())
        self.assertIn("BIZ", res.stderr)

    def test_fabricated_gb_number_is_blocked(self):
        photo_rel, shot_rel = _write_fake_photos(self.repo)
        cards = self.repo / "content/week1-cards.csv"
        _write_cards_csv(
            cards,
            [
                [
                    "2026-12-01",
                    "K-BAD-GB",
                    "假标准测试",
                    "GB 99999-2099",
                    "1.1",
                    photo_rel,
                    shot_rel,
                    "按假编号核对",
                    "无",
                ],
                [
                    "2026-12-01",
                    "K-OK",
                    "正常酱油查证",
                    "GB 2717-2018",
                    "3.2",
                    photo_rel,
                    shot_rel,
                    "对照国标",
                    "不谈功效",
                ],
            ],
        )
        # 1) 查证卡本身含未入白名单国标号
        with self.assertRaises(ValueError):
            recording_board.build_board_payload(
                card_path=cards, card_id="K-BAD-GB", repo=self.repo
            )
        # 2) 查证卡合法，但口播稿顺句夹带编造国标号 GB 99999-2099
        bad_script = self.repo / "bad_gb_script.txt"
        bad_script.write_text("对照 GB 99999-2099 选酱油。", encoding="utf-8")
        out = self.repo / "outputs/bad-gb.html"
        res = subprocess.run(
            [
                sys.executable,
                str(self.script_cli),
                "--card",
                str(cards),
                "--card-id",
                "K-OK",
                "--script",
                str(bad_script),
                "--output",
                str(out),
                "--repo",
                str(self.repo),
            ],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(res.returncode, 0)
        self.assertFalse(out.exists())
        self.assertIn("GB 99999-2099", res.stderr)

    def test_medical_redline_words_are_blocked(self):
        photo_rel, shot_rel = _write_fake_photos(self.repo)
        cards = self.repo / "content/week1-cards.csv"
        _write_cards_csv(
            cards,
            [
                [
                    "2026-12-01",
                    "K-MED",
                    "酱油核查",
                    "GB 2717-2018",
                    "3.2",
                    photo_rel,
                    shot_rel,
                    "按国标挑",
                    "不吹疗效",
                ]
            ],
        )
        for bad_phrase in ("天天吃这瓶酱油能帮你祛湿排毒", "换这个配料就能降三高"):
            bad_script = self.repo / "bad_med.txt"
            bad_script.write_text(f"对照 GB 2717-2018，{bad_phrase}。", encoding="utf-8")
            with self.subTest(bad_phrase=bad_phrase):
                with self.assertRaises(ValueError):
                    recording_board.build_board_payload(
                        card_path=cards,
                        card_id="K-MED",
                        script_path=bad_script,
                        repo=self.repo,
                    )

    def test_judgement_clause_redline_anchor_mismatch_and_heic_guard(self):
        photo_rel, shot_rel = _write_fake_photos(self.repo)
        heic_path = self.repo / "content/photos/iphone.heic"
        heic_path.write_bytes(b"\x00\x00\x00\x18ftypheic" + bytes(25000))
        mp4_path = self.repo / "content/photos/fake.mp4"
        mp4_path.write_bytes(b"\x00\x00\x00\x18ftypmp42" + bytes(25000))
        cards = self.repo / "content/week1-cards.csv"
        _write_cards_csv(
            cards,
            [
                [
                    "2026-12-01",
                    "K-MED-J",
                    "酱油核查",
                    "GB 2717-2018",
                    "3.2",
                    photo_rel,
                    shot_rel,
                    "天天喝能祛湿排毒",
                    "不吹疗效",
                ],
                [
                    "2026-12-01",
                    "K-ANCHOR",
                    "酱油核查",
                    "GB 2717-2018",
                    "3.2",
                    photo_rel,
                    shot_rel,
                    "对照国标看配料顺位",
                    "不吹疗效",
                ],
                [
                    "2026-12-01",
                    "K-HEIC",
                    "酱油核查",
                    "GB 2717-2018",
                    "3.2",
                    "content/photos/iphone.heic",
                    shot_rel,
                    "对照国标看配料顺位",
                    "不吹疗效",
                ],
                [
                    "2026-12-01",
                    "K-MP4",
                    "酱油核查",
                    "GB 2717-2018",
                    "3.2",
                    "content/photos/fake.mp4",
                    shot_rel,
                    "对照国标看配料顺位",
                    "不吹疗效",
                ],
            ],
        )
        clean_script = self.repo / "clean.txt"
        clean_script.write_text(
            "对照 GB 2717-2018 看配料表前三位，不谈功效。", encoding="utf-8"
        )
        # 1) judgement 含医疗红线词，即便 --script 干净也必须拦截
        with self.assertRaises(ValueError):
            recording_board.build_board_payload(
                card_path=cards, card_id="K-MED-J", script_path=clean_script, repo=self.repo
            )
        # 2) 脚本引用了别的白名单国标而非本卡 GB 2717-2018，必须拦截
        wrong_anchor_script = self.repo / "wrong_anchor.txt"
        wrong_anchor_script.write_text(
            "对照 GB 7718-2011 看标签通则，不谈功效。", encoding="utf-8"
        )
        with self.assertRaises(ValueError):
            recording_board.build_board_payload(
                card_path=cards, card_id="K-ANCHOR", script_path=wrong_anchor_script, repo=self.repo
            )
        # 3) 伪装成图片的 MP4 必须拦截
        with self.assertRaises(ValueError):
            recording_board.build_board_payload(
                card_path=cards, card_id="K-MP4", repo=self.repo
            )
        # 4) HEIC 无法直接解码时给出明确中文转码提示
        with self.assertRaises(ValueError) as ctx:
            recording_board.build_board_payload(
                card_path=cards, card_id="K-HEIC", repo=self.repo
            )
        self.assertIn("HEIC", str(ctx.exception))

    def test_16_9_audit_json_receipt_and_s_key_support(self):
        out_html = self.repo / "outputs/demo-16-9.html"
        audit_json = self.repo / "outputs/audit-16-9.json"
        res = subprocess.run(
            [
                sys.executable,
                str(self.script_cli),
                "--demo",
                "--ratio",
                "16:9",
                "--output",
                str(out_html),
                "--audit-json",
                str(audit_json),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        audit = json.loads(audit_json.read_text(encoding="utf-8"))
        self.assertEqual(audit["status"], "verified")
        self.assertEqual(audit["safe_zone"]["canvas"], "1920x1080")
        self.assertEqual(audit["safe_zone"]["subtitle_band"], [876, 940])
        self.assertIn('e.key === "s"', out_html.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
