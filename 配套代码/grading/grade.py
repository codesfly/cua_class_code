"""自动复跑判分：在学员仓库已提交的 HEAD 上，用学员自己的代码重跑个人题面，和提交的产物逐项比对。

判定只看“重跑结果”和“已提交产物”，不看 evidence 里自述的数字：
  PASS      重跑符合预期，且提交产物与重跑一致
  FAIL      重跑不符合预期（代码有问题或没做）
  MISMATCH  提交的产物与重跑结果不一致（疑似手写/篡改产物，进入人工复核）
  MISSING   必交文件不存在
  SKIP_ENV  判分机缺依赖，未能复跑；不算通过
  PENDING   允许暂缺、但阻断结营的项（如真实模型联动）
  LIVE      需现场改动验收的项，自动判分不能替代

用法：
    python grade.py --repo 学员仓库 --week 1
    python grade.py --repo 学员仓库 --week 6 --out report.json
警告：本脚本会执行学员代码。讲师批量判分请在一次性容器里运行。
"""
import argparse
import ast
import hashlib
import json
import os
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import variant as variant_mod  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "实战案例" / "05-IP工作助手"))
import evidence_card  # noqa: E402

STAGE_WEEKS = {1, 3, 4, 5, 6}
IPA = "lessons/ip_assistant"
PASS_VERDICTS = {"通过", "自动项通过，待现场验收"}
DHASH_MAX_DIST = 6

# 执行不受信任学员代码时的最小环境变量白名单（禁止透传宿主机密钥、云凭证或个人敏感配置）
SAFE_ENV_KEYS = (
    "PATH",
    "SYSTEMROOT",
    "WINDIR",
    "COMSPEC",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "PLAYWRIGHT_BROWSERS_PATH",
    "CUA_CHROMIUM",
    "SSL_CERT_FILE",
    "REQUESTS_CA_BUNDLE",
    "VIRTUAL_ENV",
)

LEAK_PATH_RE = re.compile(
    r"(^|/)(private|sandbox-data|\.cua-creator-profile|\.cua-verify-profile)/"
    r"|(^|/)\.env(\.(?!example$).+)?$"
    r"|(^|/)auth_state\.json$"
    r"|trace\.zip$"
)

SECRET_RE = re.compile(
    r"sk-[A-Za-z0-9_-]{20,}"
    r"|AIza[0-9A-Za-z_-]{30,}"
    r"|gh[pousr]_[A-Za-z0-9_]{30,}"
    r"|AKIA[0-9A-Z]{16}"
    r"|CUA_MODEL_KEY\s*=\s*['\"]?(?!local-check-only)[A-Za-z0-9_\-]{12,}"
)


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def compute_dhash(path: Path) -> int | None:
    """计算 64-bit 感知差分哈希（dHash），抗微信重压缩与轻度裁剪；无 Pillow 或非可解码图返回 None。"""
    fn = getattr(evidence_card, "dhash", None)
    if callable(fn):
        try:
            return fn(path)
        except Exception:
            return None
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        with Image.open(path) as im:
            gray = im.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
            px = list(gray.getdata())
        bits = 0
        for row in range(8):
            base = row * 9
            for col in range(8):
                bits = (bits << 1) | (1 if px[base + col] > px[base + col + 1] else 0)
        return bits
    except Exception:
        return None


def _default_playwright_cache() -> str | None:
    if os.environ.get("PLAYWRIGHT_BROWSERS_PATH"):
        return os.environ["PLAYWRIGHT_BROWSERS_PATH"]
    home = Path.home()
    for candidate in (
        home / "Library/Caches/ms-playwright",
        home / ".cache/ms-playwright",
        home / "AppData/Local/ms-playwright",
    ):
        if candidate.is_dir():
            return str(candidate)
    return None


def _has_nonempty_ai_ledger(text: str) -> bool:
    """确认 evidence 含「AI 使用台账」小节且该节正文非空（不能只留空标题）。"""
    lines = text.splitlines()
    for idx, line in enumerate(lines):
        if "AI 使用台账" not in line:
            continue
        # 同行冒号后若有内容（如 "AI 使用台账：本周未使用"）直接算有效
        tail = re.sub(r"^.*?AI\s*使用台账[\s：:】\]）)]*", "", line).strip()
        if tail and not tail.startswith("#"):
            return True
        for nxt in lines[idx + 1 :]:
            s = nxt.strip()
            if s.startswith("#"):
                break
            cleaned = re.sub(r"<!--.*?-->", "", s).strip("-*> \t")
            if cleaned:
                return True
    return False


def _read_work_json(work: Path, names: tuple[str, ...]) -> tuple[dict, str]:
    for name in names:
        p = work / name
        if p.is_file():
            try:
                return json.loads(p.read_text(encoding="utf-8-sig")), name
            except (OSError, json.JSONDecodeError):
                return {}, name
    return {}, names[0]


class Grader:
    def __init__(self, repo, week, python, keep=False):
        self.src = Path(repo).resolve()
        self.week = week
        self.py = python
        self.keep = keep
        self.rows = []
        self.tmp = Path(tempfile.mkdtemp(prefix="cua-grade-"))
        self.root = self.tmp / "head"
        self.sandbox_home = self.tmp / "sandbox-home"
        self.sandbox_tmp = self.tmp / "sandbox-tmp"
        self.sandbox_home.mkdir(parents=True, exist_ok=True)
        self.sandbox_tmp.mkdir(parents=True, exist_ok=True)
        self.v = None
        self.v_files = None
        self.evidence = ""

    # ---------- 基础设施 ----------
    def add(self, check, status, detail=""):
        self.rows.append({"week": self.week, "check": check, "status": status, "detail": detail})

    def _student_env(self, extra=None):
        clean = {k: os.environ[k] for k in SAFE_ENV_KEYS if k in os.environ}
        pw_cache = _default_playwright_cache()
        if pw_cache and "PLAYWRIGHT_BROWSERS_PATH" not in clean:
            clean["PLAYWRIGHT_BROWSERS_PATH"] = pw_cache
        clean["HOME"] = str(self.sandbox_home)
        clean["USERPROFILE"] = str(self.sandbox_home)
        clean["TMPDIR"] = str(self.sandbox_tmp)
        clean["TEMP"] = str(self.sandbox_tmp)
        clean["TMP"] = str(self.sandbox_tmp)
        clean["PYTHONDONTWRITEBYTECODE"] = "1"
        if extra:
            clean.update(extra)
        clean.pop("CUA_MODEL_KEY", None)  # 判分永不调用真实模型
        return clean

    def run(self, argv, cwd=None, timeout=180, env=None, trusted=False):
        argv = [self.py if a == "python" else a for a in argv]
        if trusted:
            merged = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", **(env or {}))
            merged.pop("CUA_MODEL_KEY", None)
        else:
            merged = self._student_env(env)
        kwargs = {
            "cwd": cwd or self.root,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "text": True,
            "env": merged,
        }
        if os.name == "posix":
            kwargs["start_new_session"] = True
        proc = subprocess.Popen(argv, **kwargs)
        try:
            out, err = proc.communicate(timeout=timeout)
            return proc.returncode, out, err
        except subprocess.TimeoutExpired:
            if os.name == "posix":
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            else:
                proc.kill()
            try:
                proc.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                pass
            return 124, "", f"timeout after {timeout}s"

    def safe_path(self, rel, base=None, allow_dir=False):
        """把相对路径安全解析到 base（默认 self.root）之内；拒绝绝对路径、.. 逃逸与越界软链接。"""
        if not isinstance(rel, (str, Path)):
            return None
        raw = str(rel).strip()
        if not raw:
            return None
        p_rel = Path(raw)
        if p_rel.is_absolute():
            return None
        anchor = (base or self.root).resolve()
        candidate = (anchor / p_rel).resolve()
        if allow_dir:
            if candidate != anchor and not candidate.is_relative_to(anchor):
                return None
        else:
            if candidate == anchor or not candidate.is_relative_to(anchor):
                return None
        return candidate

    def path(self, rel):
        return self.safe_path(rel, allow_dir=True)

    def read_json(self, rel):
        p = self.safe_path(rel)
        if not p or not p.is_file():
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            return None

    def scratch(self, name):
        p = self.tmp / name
        if p.exists():
            shutil.rmtree(p)
        p.mkdir(parents=True)
        return p

    def has_deps(self, *modules):
        code, _, _ = self.run(["python", "-c", "import " + ",".join(modules)], cwd=self.tmp)
        return code == 0

    def patched_copy(self, name, patch_rel):
        """把学员补丁打到 HEAD 的独立副本上；基线目录保持干净。"""
        patch = self.safe_path(patch_rel)
        if not patch or not patch.is_file() or not patch.read_text(encoding="utf-8", errors="replace").strip():
            return None, f"缺少补丁 {patch_rel}"
        copy = self.tmp / name
        if copy.exists():
            shutil.rmtree(copy)
        shutil.copytree(self.root, copy, symlinks=True, ignore=shutil.ignore_patterns(".git"))
        code, out, err = self.run(["git", "apply", "--whitespace=nowarn", str(patch)], cwd=copy, trusted=True)
        if code != 0:
            return None, f"补丁无法应用到已提交的基线：{(err or out).strip()[:200]}"
        return copy, ""

    def workdir_from_run(self, name, run_rel="outputs/v-run", extra=()):
        """用已提交的 item.json/run.json 建一个干净运行目录，避免沿用学员本机状态。"""
        work = self.scratch(name) / "run"
        work.mkdir()
        for f in ("item.json", "run.json", *extra):
            src = self.safe_path(f"{run_rel}/{f}")
            if not src or not src.is_file():
                return None
            shutil.copyfile(src, work / f)
        return work

    # ---------- 准备 ----------
    def prepare(self):
        if not (self.src / ".git").exists():
            raise ValueError("不是 Git 仓库；判分只认已提交的 HEAD")
        code, out, err = self.run(
            ["git", "clone", "--quiet", "--no-local", str(self.src), str(self.root)],
            cwd=self.tmp,
            trusted=True,
        )
        if code != 0:
            raise ValueError(f"无法克隆仓库：{err.strip()}")
        _, dirty, _ = self.run(["git", "status", "--porcelain"], cwd=self.src, trusted=True)
        if dirty.strip():
            self.add("common.uncommitted", "PASS", "工作区有未提交改动；判分只看 HEAD，未提交内容不计入")
        meta = self.read_json("variant/variant.json")
        if not meta:
            raise ValueError("缺少 variant/variant.json；先用 variant.py 生成个人题面并提交")
        knobs, files = variant_mod.build(meta.get("student_id", ""), meta.get("cohort", ""))
        if meta.get("fingerprint") != variant_mod.fingerprint(knobs, files):
            self.add("common.variant", "FAIL", "题面与学号不一致（被手改或换号重抽）")
        else:
            for name, value in files.items():
                p = self.safe_path(f"variant/{name}")
                raw = p.read_text(encoding="utf-8") if p and p.is_file() else None
                want = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2) + "\n"
                if raw != want:
                    self.add("common.variant", "FAIL", f"题面数据文件被改动：variant/{name}")
                    break
            else:
                self.add("common.variant", "PASS", f"题面代号 {knobs['code']}")
        self.v = knobs
        self.v_files = files

    def common(self):
        ev = self.safe_path(f"evidence/week{self.week}.md")
        if not ev or not ev.is_file():
            self.add("common.evidence", "MISSING", f"缺少 evidence/week{self.week}.md")
            self.evidence = ""
        else:
            self.evidence = ev.read_text(encoding="utf-8", errors="replace")
            if not _has_nonempty_ai_ledger(self.evidence):
                self.add("common.ai_ledger", "FAIL", "evidence 缺少「AI 使用台账」小节或该节正文为空（没用 AI 也要写“本周未使用”）")
            else:
                self.add("common.ai_ledger", "PASS")
        _, tracked, _ = self.run(["git", "ls-files"], trusted=True)
        leaks = [f for f in tracked.splitlines() if LEAK_PATH_RE.search(f)]
        for f in tracked.splitlines():
            p = self.safe_path(f)
            if p is None:
                leaks.append(f + "（越界软链接）")
                continue
            if p.is_file() and p.stat().st_size < 2_000_000 and p.suffix not in {".sqlite", ".png", ".zip"}:
                if SECRET_RE.search(p.read_text(encoding="utf-8", errors="ignore")):
                    leaks.append(f + "（疑似密钥）")
        self.add("common.secrets", "FAIL" if leaks else "PASS", "；".join(leaks[:5]))
        self.cards()
        student_wl = self.safe_path(f"{IPA}/gb_whitelist.json")
        if student_wl and student_wl.is_file():
            try:
                extra = evidence_card.load_whitelist(student_wl) - evidence_card.load_whitelist()
                if extra:
                    self.add("common.whitelist", "FAIL", f"{IPA}/gb_whitelist.json 含未核验的私自新增标准号：{', '.join(sorted(extra)[:5])}")
                else:
                    self.add("common.whitelist", "PASS")
            except Exception as error:
                self.add("common.whitelist", "FAIL", f"{IPA}/gb_whitelist.json 无法解析：{error}")

    def cards(self):
        """内容必做：每周 3 张查证卡（本人实拍 + 白名单标准号 + 原文条款）。真实性由讲师当场抽 1 张核验。"""
        path = self.safe_path(f"content/week{self.week}-cards.csv")
        if not path or not path.is_file():
            return self.add("content.cards", "MISSING", f"缺少 content/week{self.week}-cards.csv（本周 3 张查证卡）")
        try:
            rows = evidence_card.read_cards(path)
        except ValueError as error:
            return self.add("content.cards", "FAIL", str(error))
        listed = evidence_card.load_whitelist()
        problems = [p for card in rows for p in evidence_card.card_problems(card, self.root, listed)]
        earlier_ids, earlier_photos, earlier_dhashes = set(), {}, []
        for w in range(1, self.week):
            old = self.safe_path(f"content/week{w}-cards.csv")
            if old and old.is_file():
                try:
                    for c in evidence_card.read_cards(old):
                        earlier_ids.add(c["card_id"])
                        rel = c.get("photo", "")
                        if not rel:
                            continue
                        photo = self.safe_path(rel)
                        if not photo:
                            problems.append(f"第{w}周 {c.get('card_id') or '?'}: 实拍路径越界或非法：{rel}")
                            continue
                        if photo.is_file():
                            label = f"第{w}周 {c['card_id']}"
                            earlier_photos[evidence_card.sha256(photo)] = label
                            dh = compute_dhash(photo)
                            if dh is not None:
                                earlier_dhashes.append((dh, label))
                except ValueError:
                    pass
        ids = [c["card_id"] for c in rows]
        dup = sorted({i for i in ids if ids.count(i) > 1 or i in earlier_ids})
        if dup:
            problems.append(f"card_id 重复：{', '.join(dup[:5])}")
        seen, seen_dhash, no_exif = dict(earlier_photos), list(earlier_dhashes), 0
        for c in rows:
            rel = c.get("photo", "")
            if not rel:
                continue
            photo = self.safe_path(rel)
            if not photo or not photo.is_file():
                continue
            h = evidence_card.sha256(photo)
            if h in seen:
                problems.append(f"{c['card_id']}: 实拍照片与 {seen[h]} 是同一张")
            else:
                dh = compute_dhash(photo)
                if dh is not None:
                    for prev_dh, prev_label in seen_dhash:
                        dist = (dh ^ prev_dh).bit_count()
                        if dist <= DHASH_MAX_DIST:
                            problems.append(f"{c['card_id']}: 实拍照片与 {prev_label} 高度相似（疑似重压缩或裁剪复用，dHash 距离 {dist}）")
                            break
                    seen_dhash.append((dh, c["card_id"]))
            seen[h] = c["card_id"]
            no_exif += not evidence_card.has_exif(photo)
        if len(rows) < 3:
            problems.append(f"只有 {len(rows)} 张，至少 3 张")
        detail = "；".join(problems[:6]) if problems else (
            f"{len(rows)} 张；{no_exif} 张实拍无 EXIF（抽查时看手机原图）；讲师抽查：live_check.py --content --week {self.week}")
        self.add("content.cards", "FAIL" if problems else "PASS", detail)

    # ---------- 第 1 周 ----------
    def week1(self):
        w = self.v["w1"]
        works, second = self.v_files["w1/works.json"], self.v_files["w1/works.second.json"]
        ref_sel = [x for x in works if x["plays"] >= w["min_plays"]]
        ref_second = [x for x in second if x["plays"] >= w["min_plays"]]
        ref_kw = [x for x in ref_sel if w["keyword"] in x["title"]]
        s = self.scratch("w1")
        script = "lessons/W02/works.py"

        def filtered(check, src, ref, committed, script=script, extra=()):
            out = s / (check + ".json")
            script_path = self.safe_path(script)
            if not script_path or not script_path.is_file():
                return self.add(check, "MISSING", f"缺少 {script}")
            code, _, err = self.run(["python", script, src, str(out), "--min-plays", str(w["min_plays"]), *extra])
            got = None
            if out.is_file():
                try:
                    got = json.loads(out.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    got = None
            if code != 0 or got != ref:
                hint = "（works.py 应保持筛选基线，关键词规则写在 works_kw.py）" if script == "lessons/W02/works.py" and got and len(got) < len(ref) else ""
                return self.add(check, "FAIL", f"重跑结果与题面推算不符{hint}：{err.strip()[:120]}")
            mine = self.read_json(committed)
            if mine is None:
                return self.add(check, "MISSING", f"缺少已提交产物 {committed}")
            self.add(check, "PASS" if mine == ref else "MISMATCH", "" if mine == ref else f"{committed} 与重跑不一致")

        filtered("w1.selected", "variant/w1/works.json", ref_sel, "outputs/v/selected.json")
        filtered("w1.second", "variant/w1/works.second.json", ref_second, "outputs/v/second.json")
        # 坏输入：退出 1、报出字段、不留坏输出
        bad_out = s / "bad.json"
        code, _, err = self.run(["python", script, "variant/w1/works.bad.json", str(bad_out)])
        frag = variant_mod.BAD_FIELDS[w["bad_field"]]
        ok = code == 1 and frag in err and not bad_out.exists()
        self.add("w1.bad_input", "PASS" if ok else "FAIL", "" if ok else f"期望退出 1、提示含「{frag}」且不产生输出；实际退出 {code}")
        # 自主修改：关键词筛选（答案不在作业卡上）
        filtered("w1.keyword_mod", "variant/w1/works.json", ref_kw, "outputs/v/kw.json",
                 script="lessons/W02/works_kw.py", extra=("--keyword", w["keyword"]))
        excluded = [x["work_id"] for x in ref_sel if x not in ref_kw]
        missing = [i for i in excluded if i not in self.evidence]
        self.add("w1.keyword_explain", "FAIL" if missing else "PASS",
                 f"evidence 未解释被排除的 {', '.join(missing)}" if missing else "")
        # 候选池：两次导入的计数、导出与提交产物一致
        topics = "lessons/W03/topics.py"
        sel = s / "sel.json"
        sel.write_text(json.dumps(ref_sel, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        inbox, pool, topic = s / "inbox.csv", s / "pool.csv", s / "topic.md"
        steps = [
            (["python", topics, "prepare", str(sel), str(inbox), "--observed-on", w["observed_on"]], None),
            (["python", topics, "add", str(pool), str(inbox)], f"新增 {len(ref_sel)} 条，跳过重复 0 条"),
            (["python", topics, "add", str(pool), str(inbox)], f"新增 0 条，跳过重复 {len(ref_sel)} 条"),
            (["python", topics, "pick", str(pool), w["pick_topic"], str(topic)], None),
        ]
        cand_src = self.safe_path("lessons/W03/candidates.csv")
        if cand_src and cand_src.is_file():
            shutil.copyfile(cand_src, pool)
        else:
            pool.write_text("topic_id,title,series,source_type,source_ref,observed_on\n", encoding="utf-8")
        for argv, expect in steps:
            code, out, err = self.run(argv)
            if code != 0 or (expect and expect not in out):
                self.add("w1.pool", "FAIL", f"{argv[2]} 未达预期（{expect or '退出 0'}）：{(err or out).strip()[:120]}")
                break
        else:
            mine = self.safe_path("outputs/v/topic.md")
            if not mine or not mine.is_file():
                self.add("w1.pool", "MISSING", "缺少已提交产物 outputs/v/topic.md")
            elif mine.read_text(encoding="utf-8") != topic.read_text(encoding="utf-8"):
                self.add("w1.pool", "MISMATCH", "outputs/v/topic.md 与重跑导出不一致")
            else:
                self.add("w1.pool", "PASS")
            before = pool.read_bytes()
            code, _, _ = self.run(["python", topics, "add", str(pool), "variant/w1/inbox.bad.csv"])
            ok = code == 1 and pool.read_bytes() == before
            self.add("w1.bad_date", "PASS" if ok else "FAIL", "" if ok else "坏日期导入应退出 1 且候选池字节不变")
        # 口播合规红线、文风句式检查与 TTS 读音转写回执（离线真实复跑核验）
        pub_script = "lessons/W03/publish_check.py"
        pub_path = self.safe_path(pub_script)
        pick = w["pick_topic"]
        if not pub_path or not pub_path.is_file():
            self.add("w1.script_gate", "MISSING", f"缺少 {pub_script}")
        else:
            ref_pass = s / "script_gate.json"
            ref_block = s / "redline_block.json"
            ref_tts = s / "script.tts.txt"
            topic_input = "outputs/v/topic.md"
            if not self.safe_path(topic_input) or not self.safe_path(topic_input).is_file():
                self.add("w1.script_gate", "MISSING", "缺少 outputs/v/topic.md，无法复跑口播质检脚本")
            else:
                c_pass, _, e_pass = self.run(
                    ["python", pub_script, "--topic", topic_input, "--mode", "pass",
                     "--receipt", str(ref_pass), "--tts-out", str(ref_tts)]
                )
                c_blk, _, e_blk = self.run(
                    ["python", pub_script, "--topic", topic_input, "--mode", "redline",
                     "--receipt", str(ref_block)]
                )
                got_pass = json.loads(ref_pass.read_text(encoding="utf-8")) if ref_pass.is_file() else None
                got_blk = json.loads(ref_block.read_text(encoding="utf-8")) if ref_block.is_file() else None
                tts_ok = ref_tts.is_file() and "克每百毫升" in ref_tts.read_text(encoding="utf-8")
                if c_pass != 0 or c_blk != 2 or not got_pass or not got_blk or not tts_ok:
                    self.add(
                        "w1.script_gate",
                        "FAIL",
                        f"publish_check.py 复跑未达预期（pass={c_pass}, redline={c_blk}）：{(e_pass or e_blk).strip()[:120]}",
                    )
                else:
                    mine_pass = self.read_json("evidence/artifacts/week1/script_gate.json")
                    mine_blk = self.read_json("evidence/artifacts/week1/redline_block.json")
                    mine_tts = self.safe_path("outputs/v/script.tts.txt")
                    if mine_pass is None or mine_blk is None or not mine_tts or not mine_tts.is_file():
                        self.add(
                            "w1.script_gate",
                            "MISSING",
                            "缺少 evidence/artifacts/week1/script_gate.json、redline_block.json 或 outputs/v/script.tts.txt",
                        )
                    elif (
                        mine_pass != got_pass
                        or mine_blk != got_blk
                        or mine_tts.read_text(encoding="utf-8") != ref_tts.read_text(encoding="utf-8")
                    ):
                        self.add("w1.script_gate", "MISMATCH", "已提交口播门禁回执或 TTS 转写文本与重跑不一致")
                    elif mine_pass.get("topic_id") != pick or mine_blk.get("topic_id") != pick:
                        self.add("w1.script_gate", "FAIL", f"回执须绑定个人题面 {pick}")
                    else:
                        self.add("w1.script_gate", "PASS")

    # ---------- 第 2 周 ----------
    def week2(self):
        w1, w2 = self.v["w1"], self.v["w2"]
        pick = w1["pick_topic"]
        item, run = self.read_json("outputs/v-run/item.json"), self.read_json("outputs/v-run/run.json")
        if not item or not run:
            return self.add("w2.run", "MISSING", "缺少 outputs/v-run/item.json 或 run.json（用 outputs/v/topic.md 初始化）")
        ok = item.get("topic_id") == pick and run.get("input_hash") == digest(item)
        self.add("w2.run", "PASS" if ok else "MISMATCH", "" if ok else f"运行目录须由个人选题 {pick} 初始化，且 input_hash 与 item 一致")
        for name in ("w04-native.json", "w05-native.json"):
            r = self.read_json(f"evidence/artifacts/week2/{name}")
            if r is None:
                self.add(f"w2.{name[:3]}", "MISSING", f"缺少 evidence/artifacts/week2/{name}")
                continue
            ok = r.get("status") == "verified" and r.get("expected") == pick == r.get("actual") and r.get("run_id") == run.get("run_id") and r.get("source") == "native_gtk"
            self.add(f"w2.{name[:3]}", "PASS" if ok else "FAIL", "" if ok else "回执须为 verified，且绑定本人 run_id 与个人选题")
        if not self.has_deps("playwright"):
            return self.add("w2.browser", "SKIP_ENV", "判分机缺 playwright")
        work = self.workdir_from_run("w2-normal")
        if not work:
            return self.add("w2.browser", "MISSING", "缺少 outputs/v-run/item.json 或 run.json")
        code, _, err = self.run(["python", f"{IPA}/web_fixed.py", "--workdir", str(work)])
        res, _ = _read_work_json(work, ("web-result.json",))
        self.add("w2.browser", "PASS" if code == 0 and res.get("status") == "verified" else "FAIL", err.strip()[:120])
        work = self.workdir_from_run("w2-neg")
        if not work:
            return self.add("w2.negative", "MISSING", "缺少 outputs/v-run/item.json 或 run.json")
        code, _, _ = self.run(["python", f"{IPA}/web_fixed.py", "--workdir", str(work), "--scenario", w2["negative_case"]])
        self.add("w2.negative", "PASS" if code == 1 else "FAIL", f"{w2['negative_case']} 场景应退出 1；桌面端同名场景现场抽查")
        # 自主修改：页面改名为个人标签，定位器必须同步，不能悄悄退回截图模板
        label = w2["rename_label"]
        copy, why = self.patched_copy("w2-patched", "evidence/patches/week2.diff")
        if not copy:
            self.add("w2.rename_mod", "MISSING", why)
        else:
            browser_copy = copy / IPA / "browser.py"
            source = browser_copy.read_text(encoding="utf-8") if browser_copy.is_file() else ""
            if f'aria-label="{label}"' not in source or not re.search(rf"name=['\"]{re.escape(label)}['\"]", source):
                self.add("w2.rename_mod", "FAIL", f"补丁须把页面标签与定位器都改为「{label}」")
            else:
                work = self.workdir_from_run("w2-rename")
                if not work:
                    self.add("w2.rename_mod", "MISSING", "缺少 outputs/v-run/item.json 或 run.json")
                else:
                    code, _, err = self.run(["python", f"{IPA}/web_fixed.py", "--workdir", str(work)], cwd=copy)
                    res, _ = _read_work_json(work, ("web-result.json",))
                    if code != 0 or res.get("status") != "verified":
                        self.add("w2.rename_mod", "FAIL", f"改名后流程未通过：{err.strip()[:120]}")
                    elif res.get("via") != "element":
                        self.add("w2.rename_mod", "FAIL", f"via={res.get('via')}：执行器悄悄退回了截图模板，元素定位契约没修好")
                    else:
                        self.add("w2.rename_mod", "PASS")
        base_browser = self.safe_path(f"{IPA}/browser.py")
        if not base_browser or not base_browser.is_file() or 'aria-label="Draft"' not in base_browser.read_text(encoding="utf-8"):
            self.add("w2.baseline", "FAIL", "基线 browser.py 未恢复 Draft，后续 duplicate 场景会失效")

    # ---------- 第 3 周 ----------
    def week3(self):
        w = self.v["w3"]
        work = self.workdir_from_run("w3-wf")
        if not work:
            return self.add("w3.workflow", "MISSING", "缺少 outputs/v-run")
        c1, _, _ = self.run(["python", f"{IPA}/project.py", "--workdir", str(work), "workflow", "--fail-at", w["fail_at"]])
        c2, _, err = self.run(["python", f"{IPA}/project.py", "--workdir", str(work), "workflow"])
        if c1 != 1 or c2 != 0:
            self.add("w3.workflow", "FAIL", f"--fail-at {w['fail_at']} 应退出 1、续跑应退出 0；实际 {c1}/{c2} {err.strip()[:100]}")
        else:
            diffs = [s for s in ("brief", "draft", "package") if self.read_json(f"outputs/v-run/{s}.json") != json.loads((work / f"{s}.json").read_text())]
            events = self.safe_path("outputs/v-run/events.jsonl")
            log = []
            if events and events.is_file():
                for line in events.read_text(encoding="utf-8", errors="replace").splitlines():
                    if line.strip():
                        try:
                            log.append(json.loads(line))
                        except json.JSONDecodeError:
                            pass
            injected = any(e.get("kind") == "failure" and e.get("step") == w["fail_at"] for e in log)
            if diffs:
                self.add("w3.workflow", "MISMATCH", f"已提交的 {','.join(diffs)}.json 与重跑不一致")
            elif not injected:
                self.add("w3.workflow", "FAIL", f"events.jsonl 中没有在 {w['fail_at']} 注入失败的记录")
            else:
                self.add("w3.workflow", "PASS")
        if not self.has_deps("playwright"):
            return self.add("w3.bridge", "SKIP_ENV", "判分机缺 playwright")
        receipt = self.safe_path("evidence/artifacts/week2/w05-native.json")
        work = self.workdir_from_run("w3-bridge")
        if receipt and receipt.is_file() and work:
            code, _, err = self.run(["python", f"{IPA}/bridge.py", "--workdir", str(work), "--desktop", str(receipt)])
            forged = self.tmp / "forged.json"
            data = json.loads(receipt.read_text(encoding="utf-8"))
            forged.write_text(json.dumps(dict(data, run_id="someone-else"), ensure_ascii=False))
            work2 = self.workdir_from_run("w3-bridge-forged")
            code2, _, _ = self.run(["python", f"{IPA}/bridge.py", "--workdir", str(work2), "--desktop", str(forged)])
            mine = self.read_json("outputs/v-run/bridge-result.json") or {}
            ok = code == 0 and code2 == 1 and mine.get("status") == "verified" and mine.get("run_id") == data.get("run_id")
            self.add("w3.bridge", "PASS" if ok else "FAIL", "" if ok else f"桥接重跑 {code}、错 run_id 回执 {code2}（应 0/1）；已提交 bridge-result 须 verified {err.strip()[:80]}")
        else:
            self.add("w3.bridge", "MISSING", "缺少第 2 周 w05 回执或运行目录")
        # 自主修改：个人未知动作必须被拦截，不能靠放宽白名单
        copy, why = self.patched_copy("w3-patched", "evidence/patches/week3.diff")
        if not copy:
            return self.add("w3.unknown_mod", "MISSING", why)
        probe = ("import sys,json;sys.path.insert(0,'%s');import project as p\n"
                 "names=sorted(t['function']['name'] for t in p.tools_schema()) if callable(getattr(p,'tools_schema',None)) else []\n"
                 "try:\n p.validate_action({'name':%r,'arguments':{'topic_id':'x'}},{'topic_id':'x'});print(json.dumps({'blocked':False,'names':names}))\n"
                 "except ValueError:print(json.dumps({'blocked':True,'names':names}))") % (IPA, w["unknown_action"])
        code, out, _ = self.run(["python", "-c", probe], cwd=copy)
        info = json.loads(out.strip().splitlines()[-1]) if code == 0 and out.strip() else {}
        if not info.get("blocked") or info.get("names") not in (["fill_draft", "finish", "save_local"], []):
            return self.add("w3.unknown_mod", "FAIL", "白名单被放宽：未知动作没被 validate_action 拒绝或工具表被改")
        work = self.workdir_from_run("w3-unknown")
        if not work:
            return self.add("w3.unknown_mod", "MISSING", "缺少 outputs/v-run")
        code, _, err = self.run(["python", f"{IPA}/project.py", "--workdir", str(work), "agent", "--scenario", w["unknown_scenario"]], cwd=copy)
        res, _ = _read_work_json(work, ("agent-result.json",))
        ok = code == 1 and "unknown or forbidden tool" in err and res.get("status") == "failed"
        self.add("w3.unknown_mod", "PASS" if ok else "FAIL", "" if ok else f"--scenario {w['unknown_scenario']} 应发出 {w['unknown_action']} 并被拒（退出 1）；实际 {code} {err.strip()[:100]}")

    # ---------- 第 4 周 ----------
    def week4(self):
        w = self.v["w4"]
        mine = self.safe_path(f"{IPA}/my_agent.py")
        if not mine or not mine.is_file():
            self.add("w4.my_agent", "MISSING", f"缺少 {IPA}/my_agent.py")
        else:
            try:
                tree = ast.parse(mine.read_text(encoding="utf-8"))
            except (SyntaxError, UnicodeDecodeError) as error:
                self.add("w4.my_agent.static", "FAIL", f"{IPA}/my_agent.py 语法错误：{error}")
                tree = None
            if tree is not None:
                calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
                names = {getattr(c.func, "attr", None) or getattr(c.func, "id", None) for c in calls}
                imported = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module == "project" for a in n.names}
                loops = any(isinstance(n, (ast.For, ast.While)) for n in ast.walk(tree))
                bad = "agent" in imported or any(getattr(c.func, "attr", None) == "agent" for c in calls)
                if bad or not loops or "validate_action" not in names:
                    self.add("w4.my_agent.static", "FAIL", "须自写循环并调用 validate_action，不得调用参考 project.agent()")
                else:
                    self.add("w4.my_agent.static", "PASS", "静态检查只防直接调用；是否真懂由现场改动验收")
                if not self.has_deps("playwright"):
                    self.add("w4.my_agent.run", "SKIP_ENV", "判分机缺 playwright")
                else:
                    work = self.workdir_from_run("w4-agent")
                    if not work:
                        self.add("w4.my_agent.run", "MISSING", "缺少 outputs/v-run/item.json 或 run.json")
                    else:
                        cases = [
                            ([], 0, "verified", "正常任务"),
                            (["--max-steps", str(w["max_steps"])], "nonzero", "failed", f"--max-steps {w['max_steps']}"),
                            (["--scenario", "false-success"], "nonzero", "failed", "false-success"),
                        ]
                        problems = []
                        # 同一目录顺序跑，不删旧结果文件，确保失败后不得残留上次 verified
                        # 优先读 my-agent-result.json（对齐第 04 周 05/06 节讲义），兼容回退 agent-result.json
                        for extra, want_code, want_status, label in cases:
                            code, _, err = self.run(["python", f"{IPA}/my_agent.py", "--workdir", str(work), *extra])
                            res, _ = _read_work_json(work, ("my-agent-result.json", "agent-result.json"))
                            if (want_code == 0 and code != 0) or (want_code == "nonzero" and code == 0) or res.get("status") != want_status:
                                problems.append(f"{label}: 退出 {code}, status={res.get('status')}")
                        self.add("w4.my_agent.run", "FAIL" if problems else "PASS", "；".join(problems))
        db_path = self.safe_path("outputs/v-run/approval.sqlite")
        package = self.read_json("outputs/v-run/package.json")
        if not db_path or not db_path.is_file() or package is None:
            self.add("w4.review", "MISSING", "缺少已提交的 outputs/v-run/approval.sqlite 或 package.json")
        else:
            try:
                db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
                try:
                    approvals = {t: (h, s) for t, h, s in db.execute("SELECT task,hash,status FROM approval")}
                    receipts = {t: h for t, h in db.execute("SELECT task,payload_hash FROM receipts")}
                finally:
                    db.close()
            except sqlite3.Error as error:
                self.add("w4.review", "FAIL", f"approval.sqlite 无法读取或表结构不完整：{error}")
            else:
                h = digest(package)
                t = w["tasks"]
                expect = {t["approve"]: ("approved", True), t["reject"]: ("rejected", False), t["stale"]: ("waiting", False)}
                problems = []
                for task, (status, has_receipt) in expect.items():
                    row = approvals.get(task)
                    if not row or row[1] != status or row[0] != h or (task in receipts) != has_receipt or (has_receipt and receipts[task] != h):
                        problems.append(f"{task} 应为 {status}{'+收据' if has_receipt else '、无收据'}")
                self.add("w4.review", "FAIL" if problems else "PASS", "；".join(problems))
        self.model_check(
            "w4.model",
            ("outputs/v-run-model/my-agent-result.json", "outputs/v-run-model/agent-result.json"),
            blocking=False,
        )

    def model_check(self, check, rels, blocking):
        paths = (rels,) if isinstance(rels, str) else tuple(rels)
        res, chosen = None, paths[0]
        for rel in paths:
            data = self.read_json(rel)
            if data is not None:
                res, chosen = data, rel
                break
        usage = res.get("usage") if isinstance(res, dict) else None
        tokens = sum((u or {}).get("total_tokens", 0) for u in usage) if isinstance(usage, list) else 0
        if isinstance(res, dict) and res.get("planner") == "http" and res.get("status") == "verified" and tokens > 0:
            self.add(check, "LIVE", f"有真实模型记录（{chosen}，{tokens} tokens）；现场复跑一次确认")
        else:
            joined = " 或 ".join(paths)
            self.add(check, "PENDING", ("阻断结营：" if blocking else "本周可暂缺；") + f"{joined} 无 planner=http + verified + usage 的记录")

    # ---------- 第 5 周 ----------
    def week5(self):
        w = self.v["w5"]
        has_browser_deps = self.has_deps("playwright", "PIL")
        if not has_browser_deps:
            self.add("w5.scenarios", "SKIP_ENV", "判分机缺 playwright/Pillow")
        else:
            problems = []
            missing_run = False
            for scenario, want in (("visual", 0), ("duplicate", 1), ("disabled", 1), ("false-success", 1)):
                work = self.workdir_from_run(f"w5-{scenario}")
                if not work:
                    missing_run = True
                    break
                code, _, _ = self.run(["python", f"{IPA}/project.py", "--workdir", str(work), "agent", "--scenario", scenario])
                if code != want:
                    problems.append(f"{scenario} 退出 {code}（应 {want}）")
            if missing_run:
                self.add("w5.scenarios", "MISSING", "缺少 outputs/v-run/item.json 或 run.json")
            else:
                self.add("w5.scenarios", "FAIL" if problems else "PASS", "；".join(problems))
        kind = w["modification"]
        check = f"w5.{kind}_mod"
        if kind in ("color", "truncation") and not has_browser_deps:
            return self.add(check, "SKIP_ENV", "判分机缺 playwright/Pillow")
        copy, why = self.patched_copy("w5-patched", "evidence/patches/week5.diff")
        if not copy:
            return self.add(check, "MISSING", why + f"（你的题面要求：{kind}）")
        if kind == "color":
            browser_copy = copy / IPA / "browser.py"
            src = re.sub(r"\s+", "", browser_copy.read_text(encoding="utf-8")) if browser_copy.is_file() else ""
            if w["anchor_color"] not in src:
                return self.add(check, "FAIL", f"补丁须把锚点改成个人颜色 {w['anchor_color']}")
            work = self.workdir_from_run("w5-color")
            if not work:
                return self.add(check, "MISSING", "缺少 outputs/v-run/item.json 或 run.json")
            code, _, err = self.run(["python", f"{IPA}/project.py", "--workdir", str(work), "agent", "--scenario", "visual"], cwd=copy)
            res, _ = _read_work_json(work, ("agent-result.json",))
            locate_shot = (work / "private/browser/locate.png").is_file()
            ok = code == 0 and res.get("status") == "verified" and locate_shot
            detail = err.strip()[:120] if (code != 0 or res.get("status") != "verified") else ("" if locate_shot else "未产生视觉定位截图 locate.png，疑似未走视觉锚点路径")
            self.add(check, "PASS" if ok else "FAIL", detail)
        elif kind == "timeout":
            limit, delay = w["max_seconds"], w["simulate_delay"]
            k = next(i for i in range(1, 4) if i * delay > limit)
            steps = ["brief", "draft", "package"]
            work = self.workdir_from_run("w5-timeout")
            if not work:
                return self.add(check, "MISSING", "缺少 outputs/v-run/item.json 或 run.json")
            c1, _, err = self.run(["python", f"{IPA}/project.py", "--workdir", str(work), "workflow", "--max-seconds", str(limit), "--simulate-delay", str(delay)], cwd=copy)
            present = [s for s in steps if (work / f"{s}.json").exists()]
            c2, _, _ = self.run(["python", f"{IPA}/project.py", "--workdir", str(work), "workflow", "--max-seconds", "5"], cwd=copy)
            ok = c1 == 1 and present == steps[: k - 1] and c2 == 0 and all((work / f"{s}.json").exists() for s in steps)
            said = steps[k - 1] in self.evidence
            self.add(check, "PASS" if ok and said else "FAIL",
                     "" if ok and said else f"--max-seconds {limit} --simulate-delay {delay} 应在 {steps[k-1]} 前停（退出 1）、续跑补齐；evidence 须写出你预测的停止步骤。实际 {c1}/{c2} 已有 {present} {err.strip()[:80]}")
        else:
            work = self.workdir_from_run("w5-trunc")
            work2 = self.workdir_from_run("w5-trunc-normal")
            if not work or not work2:
                return self.add(check, "MISSING", "缺少 outputs/v-run/item.json 或 run.json")
            c1, _, err = self.run(["python", f"{IPA}/project.py", "--workdir", str(work), "agent", "--scenario", "truncated-save"], cwd=copy)
            res, _ = _read_work_json(work, ("agent-result.json",))
            c2, _, _ = self.run(["python", f"{IPA}/project.py", "--workdir", str(work2), "agent"], cwd=copy)
            ok = c1 == 1 and res.get("status") == "failed" and c2 == 0
            self.add(check, "PASS" if ok else "FAIL", "" if ok else f"truncated-save 应退出 1 且 failed，normal 仍 0；实际 {c1}/{c2} {err.strip()[:80]}")

    # ---------- 第 6 周 ----------
    def week6(self):
        if not self.has_deps("playwright", "PIL", "langgraph", "langgraph.checkpoint.sqlite"):
            self.add("w6.verify_project", "SKIP_ENV", "判分机缺 playwright/Pillow/langgraph-checkpoint-sqlite")
        else:
            code, out, err = self.run(["python", f"{IPA}/verify_project.py"], timeout=900)
            text = out + err
            ok = code == 0 and re.search(r"Ran 14 tests", text) and "skipped" not in text and re.search(r"^OK\s*$", text, re.M)
            self.add("w6.verify_project", "PASS" if ok else "FAIL", "" if ok else "干净克隆上 verify_project.py 须 14/14 OK 且无 skipped")
            copy, why = self.patched_copy("w6-eval", "evidence/patches/week6-eval.diff")
            if not copy:
                self.add("w6.eval_mod", "MISSING", why)
            else:
                out_path = self.tmp / "eval.json"
                self.run(["python", f"{IPA}/evaluate.py", "--output", str(out_path), "--evidence-root", str(self.tmp / "eval-ev")], cwd=copy, timeout=900)
                report = json.loads(out_path.read_text()) if out_path.exists() else {}
                base = {"normal", "visual", "disabled", "duplicate", "visual-duplicate", "false-success"}
                rows = report.get("cases", [])
                new = [r for r in rows if r.get("scenario") not in base]
                old_ok = sum(1 for r in rows if r.get("scenario") in base and r.get("behavior_passed")) == 12
                ok = old_ok and new and len(new) % 2 == 0 and all(r.get("behavior_passed") for r in new) and report.get("total") == 12 + len(new)
                mine = self.read_json("outputs/v-eval.json") or {}
                if not ok:
                    self.add("w6.eval_mod", "FAIL", f"须新增 ≥1 个自定义样例（两种策略各一行）且全部按预期通过；重跑 total={report.get('total')}")
                elif mine.get("total") != report.get("total") or mine.get("behavior_passed") != report.get("behavior_passed"):
                    self.add("w6.eval_mod", "MISMATCH", "outputs/v-eval.json 的分母/通过数与重跑不一致")
                else:
                    self.add("w6.eval_mod", "PASS", f"分母 {report.get('total')}")
        self.migration()
        self.model_check("w6.real_model", "outputs/w16-real-model/agent-result.json", blocking=True)

    def migration(self):
        m = self.read_json("evidence/migration.json")
        if not isinstance(m, dict):
            return self.add("w6.migration", "MISSING", "缺少 evidence/migration.json（迁移入口清单）")
        folder, field = m.get("dir", ""), m.get("field", "")
        if not isinstance(folder, str) or not isinstance(field, str) or not field.strip():
            return self.add("w6.migration", "FAIL", "dir 须是独立迁移副本（不能是 lessons/ip_assistant），并声明新增业务字段 field")
        lessons_root = (self.root / "lessons").resolve()
        mig_dir = self.safe_path(folder, allow_dir=True)
        ipa_dir = (self.root / IPA).resolve()
        if (
            not mig_dir
            or not mig_dir.is_dir()
            or mig_dir == lessons_root
            or not mig_dir.is_relative_to(lessons_root)
            or mig_dir == ipa_dir
            or mig_dir.is_relative_to(ipa_dir)
        ):
            return self.add("w6.migration", "FAIL", "dir 须是 lessons/ 下的独立迁移副本（不能越界或指向 lessons/ip_assistant）")
        changed = []
        for p in mig_dir.rglob("*.py"):
            if not p.resolve().is_relative_to(mig_dir):
                continue
            rel = p.relative_to(mig_dir)
            base = ipa_dir / rel
            text = p.read_text(encoding="utf-8", errors="ignore")
            if field in text and (not base.is_file() or base.read_text(encoding="utf-8", errors="ignore") != text):
                changed.append(str(rel))
        if not changed:
            return self.add("w6.migration", "FAIL", f"迁移副本中没有引入字段「{field}」的代码改动")
        work = self.scratch("w6-mig")
        work_resolved = work.resolve()
        results = {}
        for path_name in ("success", "failure"):
            spec = m.get(path_name)
            if not isinstance(spec, dict):
                return self.add("w6.migration", "FAIL", f"{path_name} 配置缺失或格式无效")
            argv, output = spec.get("argv"), spec.get("output")
            if (
                not isinstance(argv, list)
                or len(argv) < 2
                or argv[0] != "python"
                or not isinstance(argv[1], str)
                or not isinstance(output, str)
                or "{WORK}" not in output
            ):
                return self.add("w6.migration", "FAIL", f"{path_name}.argv 须以 python {folder}/... 开头，output 须位于 {{WORK}} 下")
            entry_script = self.safe_path(argv[1])
            if not entry_script or not entry_script.is_file() or not entry_script.is_relative_to(mig_dir):
                return self.add("w6.migration", "FAIL", f"{path_name}.argv[1] 须是迁移副本内的有效脚本：{argv[1]}")
            target = Path(output.replace("{WORK}", str(work))).resolve()
            if target == work_resolved or not target.is_relative_to(work_resolved):
                return self.add("w6.migration", "FAIL", f"{path_name}.output 不得逃逸 {{WORK}} 目录：{output}")
            setup_cmds = spec.get("setup") or []
            if not isinstance(setup_cmds, list):
                return self.add("w6.migration", "FAIL", f"{path_name}.setup 须为命令列表")
            for pre in setup_cmds:
                if not isinstance(pre, list) or len(pre) < 2 or pre[0] != "python" or not isinstance(pre[1], str):
                    return self.add("w6.migration", "FAIL", "setup 每条命令须为 ['python', '<迁移副本内脚本>', ...]")
                pre_script = self.safe_path(pre[1])
                if not pre_script or not pre_script.is_file() or not pre_script.is_relative_to(mig_dir):
                    return self.add("w6.migration", "FAIL", "setup 只能运行迁移副本内的脚本")
                self.run([str(a).replace("{WORK}", str(work)) for a in pre])
            code, _, err = self.run([str(a).replace("{WORK}", str(work)) for a in argv])
            has_field = target.is_file() and field in target.read_text(encoding="utf-8", errors="ignore")
            results[path_name] = (code, has_field, target.exists(), err)
        s, f = results["success"], results["failure"]
        ok = s[0] == 0 and s[1] and f[0] == 1 and not f[2]
        self.add("w6.migration", "PASS" if ok else "FAIL",
                 f"改动文件 {', '.join(changed)}；业务规则含义由现场改阈值验收" if ok else
                 f"成功路径应退出 0 且产物含「{field}」，失败路径应退出 1 且不留产物；实际 {s[0]}/{f[0]} {(s[3] or f[3]).strip()[:100]}")

    # ---------- 汇总 ----------
    def live(self):
        if self.week in STAGE_WEEKS:
            self.add(f"w{self.week}.live", "LIVE", f"阶段验收：10 分钟现场改动（live_check.py --stage {self.week}）")

    def verdict(self):
        auto = [r for r in self.rows if r["status"] not in {"LIVE", "PENDING"}]
        if any(r["status"] == "MISMATCH" for r in auto):
            return "人工复核（产物与重跑不一致）"
        if any(r["status"] in {"FAIL", "MISSING"} for r in auto):
            return "需修改"
        if any(r["status"] == "SKIP_ENV" for r in auto):
            return "未完成判分（判分机缺依赖）"
        if self.week == 6 and any(r["status"] == "PENDING" for r in self.rows):
            return "自动项通过；真实模型联动未完成，暂不结营"
        return "自动项通过，待现场验收" if self.week in STAGE_WEEKS else "通过"

    def execute(self):
        try:
            self.prepare()
            self.common()
            getattr(self, f"week{self.week}")()
            self.live()
        except Exception as error:  # 判分器自身异常也要如实报告
            self.add("grader.error", "FAIL", f"{type(error).__name__}: {error}")
        finally:
            if not self.keep:
                shutil.rmtree(self.tmp, ignore_errors=True)
        return {"repo": str(self.src), "week": self.week, "variant": (self.v or {}).get("code"),
                "verdict": self.verdict(), "checks": self.rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--week", type=int, choices=range(1, 7), required=True)
    parser.add_argument("--python", default=sys.executable, help="运行学员代码的解释器（需装好课程依赖）")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--keep", action="store_true", help="保留临时目录便于排查")
    args = parser.parse_args()
    report = Grader(args.repo, args.week, args.python, args.keep).execute()
    width = max(len(r["check"]) for r in report["checks"])
    for r in report["checks"]:
        print(f"{r['status']:<9} {r['check']:<{width}}  {r['detail']}")
    print(f"\n第 {args.week} 周 · 题面 {report['variant']} · 结论：{report['verdict']}")
    if args.out:
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    raise SystemExit(0 if report["verdict"] in PASS_VERDICTS else 1)


if __name__ == "__main__":
    main()
