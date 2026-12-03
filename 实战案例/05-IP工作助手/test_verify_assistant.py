"""Tests for 查证助手（线 B）."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from verify_assistant import split_ingredients

SCRIPT = Path(__file__).with_name("verify_assistant.py")


class VerifyAssistantTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="cua-verify-")
        self.repo = Path(self.tmp.name)
        (self.repo / "label.txt").write_text("配料：水、非转基因大豆、小麦、食用盐、白砂糖", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.repo, capture_output=True, text=True)

    def test_split_keeps_order(self):
        self.assertEqual(split_ingredients("配料：水、大豆，小麦"), ["水", "大豆", "小麦"])

    def test_unlisted_code_stops_before_browser(self):
        res = self.run_cli("lookup", "--workdir", "run", "--gb-code", "GB 99999-2024", "--clause", "1", "--label", "label.txt")
        self.assertEqual(res.returncode, 1)
        self.assertIn("whitelist", res.stderr)

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "Playwright not installed")
    def test_lookup_stops_on_ambiguous_or_missing_and_cards_need_human_fields(self):
        for scenario in ("duplicate", "missing"):
            res = self.run_cli("lookup", "--workdir", f"run-{scenario}", "--gb-code", "GB 2717-2018", "--clause", "3.2",
                               "--label", "label.txt", "--scenario", scenario)
            self.assertEqual(res.returncode, 1, scenario)
            self.assertFalse((self.repo / f"run-{scenario}/gb_shot.png").exists())
        res = self.run_cli("lookup", "--workdir", "run", "--gb-code", "GB 2717-2018", "--clause", "3.2", "--label", "label.txt")
        self.assertEqual(res.returncode, 0, res.stderr)
        record = json.loads((self.repo / "run/lookup.json").read_text(encoding="utf-8"))
        self.assertEqual(record["status"], "needs_human_judgement")
        self.assertEqual(record["label_first"], "水")
        self.assertTrue((self.repo / "run/gb_shot.png").exists())
        # 没有本人实拍：拒绝组卡
        res = self.run_cli("card", "--workdir", "run", "--cards", "content/week1-cards.csv", "--card-id", "K1",
                           "--title", "酱油先看什么", "--photo", "content/photos/none.jpg", "--judgement", "先看顺位", "--rejected", "不讲功效")
        self.assertEqual(res.returncode, 1)
        photo = self.repo / "content/photos/k1.jpg"
        photo.parent.mkdir(parents=True)
        photo.write_bytes(b"\xff\xd8\xff\xe1" + b"Exif\x00\x00" + bytes(range(256)) * 100)
        res = self.run_cli("card", "--workdir", "run", "--cards", "content/week1-cards.csv", "--card-id", "K1",
                           "--title", "酱油先看什么", "--photo", "content/photos/k1.jpg", "--judgement", "先看顺位", "--rejected", "不讲功效")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("课程模拟", res.stderr)
        res = self.run_cli("card", "--workdir", "run", "--cards", "content/week1-cards.csv", "--card-id", "K1",
                           "--title", "重复", "--photo", "content/photos/k1.jpg", "--judgement", "x", "--rejected", "y")
        self.assertEqual(res.returncode, 1)

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "Playwright not installed")
    def test_lookup_normalizes_lowercase_and_em_dash(self):
        res = self.run_cli("lookup", "--workdir", "run-norm", "--gb-code", "gb  2717—2018", "--clause", "3.2", "--label", "label.txt")
        self.assertEqual(res.returncode, 0, res.stderr)
        record = json.loads((self.repo / "run-norm/lookup.json").read_text(encoding="utf-8"))
        self.assertEqual(record["gb_code"], "GB 2717-2018")

    def test_evidence_card_blocks_path_alias_duplicate_bytes_mp4_and_computes_dhash(self):
        import evidence_card

        photos = self.repo / "content/photos"
        photos.mkdir(parents=True, exist_ok=True)
        img_a = photos / "a.jpg"
        img_b = photos / "b_copy.jpg"
        mp4 = photos / "clip.mp4"
        payload = b"\xff\xd8\xff\xe1" + b"Exif\x00\x00" + bytes(range(256)) * 100
        img_a.write_bytes(payload)
        img_b.write_bytes(payload)
        mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42" + bytes(25000))
        shot = photos / "shot.png"
        shot.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(120))

        listed = evidence_card.load_whitelist()
        base = {
            "observed_on": "2026-12-01",
            "card_id": "K-CHECK",
            "title": "酱油核查",
            "gb_code": "GB 2717-2018",
            "clause": "3.2",
            "judgement": "按国标看顺位",
            "rejected": "不谈功效",
        }
        # 1) ./ 路径别名指向同一文件 -> 必须拦截
        p_alias = evidence_card.card_problems(
            {**base, "photo": "./content/photos/a.jpg", "gb_shot": "content/photos/a.jpg"},
            self.repo,
            listed,
        )
        self.assertTrue(any("同一个文件" in m for m in p_alias), p_alias)
        # 2) 不同文件名但内容字节完全相同 -> 必须拦截
        p_bytes = evidence_card.card_problems(
            {**base, "photo": "content/photos/a.jpg", "gb_shot": "content/photos/b_copy.jpg"},
            self.repo,
            listed,
        )
        self.assertTrue(any("同一个文件" in m for m in p_bytes), p_bytes)
        # 3) MP4 视频冒充图片 -> 必须拦截
        p_mp4 = evidence_card.card_problems(
            {**base, "photo": "content/photos/clip.mp4", "gb_shot": "content/photos/shot.png"},
            self.repo,
            listed,
        )
        self.assertTrue(any("不是图片" in m for m in p_mp4), p_mp4)
        # 4) dhash 感知哈希计算
        if importlib.util.find_spec("PIL"):
            from PIL import Image, ImageDraw

            real1 = photos / "real1.png"
            real2 = photos / "real2.png"
            im = Image.new("RGB", (120, 80), (240, 240, 240))
            draw = ImageDraw.Draw(im)
            draw.rectangle((10, 10, 55, 70), fill=(20, 40, 160))
            im.save(real1)
            im.resize((90, 60)).save(real2)
            h1 = evidence_card.dhash(real1)
            h2 = evidence_card.dhash(real2)
            self.assertIsInstance(h1, int)
            self.assertIsInstance(h2, int)
            self.assertLessEqual(evidence_card.hamming_distance(h1, h2), 4)

    def test_daily_goods_gb_and_qb_standards_in_whitelist(self):
        import evidence_card

        listed = evidence_card.load_whitelist()
        self.assertEqual(evidence_card.normalize("qb/t 1224—2012"), "QB/T 1224-2012")
        self.assertTrue(evidence_card.is_listed("QB/T 1224", listed))
        self.assertTrue(evidence_card.is_listed("GB/T 20808-2022", listed))
        self.assertFalse(evidence_card.is_listed("QB/T 99999-2025", listed))


if __name__ == "__main__":
    unittest.main(verbosity=2)
