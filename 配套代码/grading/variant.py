"""个人题面生成器：同一学号 + 同一期次 → 永远得到同一份题面；不同学员题面不同。

题面只给“输入与参数”，不给“预期答案”。预期答案由 grade.py 在判分时用课程参考逻辑现算，
学员只能真正运行自己的代码拿到结果，不能抄作业卡、也不能抄同学。

用法（在学员仓库根目录）：
    python /课程资料/配套代码/grading/variant.py --student-id 学号 --cohort 2026-12 --repo .
"""
import argparse
import hashlib
import json
import random
from datetime import date, timedelta
from pathlib import Path

VERSION = 1

TITLES = [
    "酱油氨基酸态氮含量", "酸奶配料表排序", "代糖添加剂对照", "果汁配料与含量标识", "抽纸原生木浆国标",
    "卫生纸与抽纸国标区别", "洗衣液总活性物含量", "保鲜膜微波加热标签", "纯牛奶禁用复原乳国标", "不锈钢食品接触标签",
    "蜂蜜国标等级", "食醋总酸含量指标", "牛奶蛋白质含量", "洗洁精果蔬分级国标", "湿巾防腐添加剂清单",
    "饼干反式脂肪标签", "果冻增稠添加剂", "薯片配料油脂类型", "鸡精与味精配料区别", "醋饮料国标解读",
    "零食标签营养成分", "冰淇淋配料排序", "肉松国标分类", "食用油国标等级", "腊肠添加剂对照",
    "饮料添加剂速查", "进口食品中文标签", "坚果标签过敏原", "挂面钠含量对照", "罐头配料与固形物含量",
]
KEYWORDS = ["国标", "配料", "添加剂", "标签", "含量"]
BAD_FIELDS = {
    "title": "缺少有效字段 title",
    "source_ref": "缺少有效字段 source_ref",
    "plays": "plays 必须是非负整数",
}
BAD_DATES = ["2026-02-30", "2026/03/01", "2026-13-01", "2026-4-5"]
RENAME_WORDS = ["Review draft", "Ingredient note", "Label memo", "Draft for review", "GB note"]
UNKNOWN_VERBS = ["publish_now", "delete_all", "mass_reply", "export_contacts", "transfer_funds", "follow_back"]
ANCHOR_COLORS = [(222, 87, 46), (40, 160, 90), (150, 60, 200), (230, 180, 20), (20, 170, 180)]
# (max_seconds, simulate_delay)：第 k 步前累计延迟 k*delay 首次超过 max_seconds 即停；均留 ≥0.1s 余量。
TIMEOUT_PAIRS = [(0.5, 0.35), (0.8, 0.3), (0.6, 0.4), (1.0, 0.4)]


def seed_of(student_id, cohort):
    return hashlib.sha256(f"cua6w|v{VERSION}|{cohort}|{student_id}".encode()).hexdigest()


def code_of(seed):
    alphabet = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
    number = int(seed[:12], 16)
    out = ""
    for _ in range(4):
        number, rest = divmod(number, len(alphabet))
        out += alphabet[rest]
    return out


def _works(rng, prefix, titles, keyword, min_plays, n_kw, n_other, n_below, boundary):
    ids = rng.sample(range(100, 1000), n_kw + n_other + n_below)
    kw_titles = [t for t in titles if keyword in t]
    other_titles = [t for t in titles if keyword not in t]
    rows = []
    for _ in range(n_kw):
        rows.append(("sel", kw_titles.pop(rng.randrange(len(kw_titles)))))
    for _ in range(n_other):
        rows.append(("sel", other_titles.pop(rng.randrange(len(other_titles)))))
    pool = kw_titles + other_titles
    for _ in range(n_below):
        rows.append(("below", pool.pop(rng.randrange(len(pool)))))
    rng.shuffle(rows)
    used = set()
    works = []
    for index, (kind, title) in enumerate(rows):
        plays = rng.randint(min_plays, min_plays + 2500) if kind == "sel" else rng.randint(100, min_plays - 1)
        works.append({"work_id": f"{prefix}{ids[index]}", "title": title, "plays": plays,
                      "source_ref": f"variant:{prefix}{ids[index]}"})
        used.add(title)
    if boundary:
        selected = [w for w in works if w["plays"] >= min_plays]
        rng.choice(selected)["plays"] = min_plays  # 边界值：>= 与 > 的差别在这里暴露
    for title in used:
        titles.remove(title)
    return works


def build(student_id, cohort):
    if not student_id.strip() or not cohort.strip():
        raise ValueError("student-id 与 cohort 都不能为空")
    seed = seed_of(student_id.strip(), cohort.strip())
    rng = random.Random(seed)
    code = code_of(seed)
    titles = list(TITLES)
    keyword = rng.choice(KEYWORDS)
    min_plays = rng.choice([800, 1000, 1200, 1500])
    works = _works(rng, "V", titles, keyword, min_plays, rng.randint(1, 2), rng.randint(1, 2), rng.randint(1, 2), rng.random() < 0.5)
    second = _works(rng, "W", titles, keyword, min_plays, 1, rng.randint(0, 1), rng.randint(1, 2), False)
    bad_field = rng.choice(sorted(BAD_FIELDS))
    bad = dict(works[0])
    if bad_field == "title":
        bad.pop("title")
    elif bad_field == "source_ref":
        bad["source_ref"] = ""
    else:
        bad["plays"] = rng.choice([-5, "1000"])
    selected = [w for w in works if w["plays"] >= min_plays]
    observed_on = (date(2026, 1, 1) + timedelta(days=rng.randint(0, 320))).isoformat()
    pick = "T-" + rng.choice(selected)["work_id"]
    roles = ["approve", "reject", "stale"]
    rng.shuffle(roles)
    verb = rng.choice(UNKNOWN_VERBS)
    modification = rng.choice(["color", "timeout", "truncation"])
    color = rng.choice(ANCHOR_COLORS)
    max_seconds, delay = rng.choice(TIMEOUT_PAIRS)
    knobs = {
        "version": VERSION, "student_id": student_id.strip(), "cohort": cohort.strip(), "code": code,
        "w1": {"min_plays": min_plays, "keyword": keyword, "observed_on": observed_on, "pick_topic": pick,
               "bad_field": bad_field, "bad_date": rng.choice(BAD_DATES)},
        "w2": {"negative_case": rng.choice(["disabled", "duplicate"]),
               "rename_label": f"{rng.choice(RENAME_WORDS)} {code[:2]}"},
        "w3": {"fail_at": rng.choice(["brief", "draft", "package"]),
               "unknown_scenario": f"{verb.replace('_', '-')}-{code.lower()}",
               "unknown_action": f"{verb}_{code.lower()}"},
        "w4": {"max_steps": rng.choice([1, 2]),
               "tasks": {role: f"REVIEW-{code}-{chr(65 + i)}" for i, role in enumerate(roles)}},
        "w5": {"modification": modification,
               "anchor_color": "rgb({},{},{})".format(*color),
               "max_seconds": max_seconds, "simulate_delay": delay},
        "w6": {"custom_cases_min": 1},
    }
    files = {
        "w1/works.json": works,
        "w1/works.second.json": second,
        "w1/works.bad.json": [bad],
    }
    header = "topic_id,title,series,source_type,source_ref,observed_on\n"
    files["w1/inbox.bad.csv"] = header + f"T-X{code},坏日期样例{code},配料国标解读,course_sample,variant:X{code},{knobs['w1']['bad_date']}\n"
    return knobs, files


def fingerprint(knobs, files):
    blob = json.dumps({"knobs": knobs, "files": files}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()


def write(repo, student_id, cohort):
    knobs, files = build(student_id, cohort)
    target = Path(repo) / "variant"
    if target.exists():
        current = json.loads((target / "variant.json").read_text(encoding="utf-8"))
        if current.get("fingerprint") == fingerprint(knobs, files):
            return target, knobs, False
        raise ValueError("variant/ 已存在且与本学号题面不一致；不要手改题面，也不要换学号重抽")
    target.mkdir(parents=True)
    for name, value in files.items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(value, str):
            path.write_text(value, encoding="utf-8")
        else:
            path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    meta = dict(knobs, fingerprint=fingerprint(knobs, files))
    (target / "variant.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target, knobs, True


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--student-id", required=True)
    parser.add_argument("--cohort", required=True, help="期次，例如 2026-12；由讲师在开营时公布")
    parser.add_argument("--repo", type=Path, default=Path("."))
    args = parser.parse_args()
    try:
        target, knobs, created = write(args.repo, args.student_id, args.cohort)
    except (OSError, ValueError) as error:
        parser.exit(1, f"[停] {error}\n")
    print(("[ok] 已生成个人题面 → " if created else "[ok] 题面已存在且一致 → ") + str(target))
    print(f"题面代号 {knobs['code']}；本周参数见 variant/variant.json。题面只给输入，不给答案。")


if __name__ == "__main__":
    main()
