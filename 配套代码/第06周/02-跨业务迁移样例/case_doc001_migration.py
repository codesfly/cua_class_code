"""W16 · 非自媒体场景迁移参考样板（支持默认 DOC001 与四大高专业度行业模板，对齐第 6 周 `evidence/migration.json` 契约）。

本脚本演示如何将“业务字段解析 + 准入阻断规则”与“原子写盘 + 明确退出码”拆清，
直接满足第 6 周作业 `evidence/migration.json` 的双路径自动判分契约：
  - 成功路径：业务准入校验通过时，原子写出含对应业务字段的结果 JSON（`published=false`），退出码 0；
  - 失败路径：触发业务红线或缺失必填字段时，打印中文 `[停]` 报错，**不留任何产物文件**，退出码 1。

内置 5 套场景（`--scenario auto` 会按文档内 `场景类型：` 自动识别，未标时默认按 `doc001` 解析）：
  1. `doc001`       — 默认行业资料台账（核对 `review_status == "已核对"`）
  2. `ecommerce`    — 电商多平台上架合规巡检与草稿核验（字段 `cma_report_no`：核验 CMA 编号、拦极限词与破底价）
  3. `erp_quote`    — 外贸/制造老桌面 ERP 询盘核价交接（字段 `gross_margin_pct`：核验桌面 ERP 回执与 18% 毛利红线/主管特批）
  4. `bidding`      — 招投标资质与公开标准多源取证（字段 `standard_status`：拦已废止标准与开标前过期证书）
  5. `store_ticket` — 连锁门店多后台客诉分级拦截（字段 `risk_level`：常规咨询拟待审草稿，涉食安/退赔高危词强制停手转人工）

`evidence/migration.json` 写法示例（以 `ecommerce` 为例，放进学员独立副本 `lessons/ip_assistant_migration/`）：
{
  "dir": "lessons/ip_assistant_migration",
  "field": "cma_report_no",
  "success": {
    "argv": ["python", "lessons/ip_assistant_migration/case_doc001_migration.py", "--scenario", "ecommerce", "--input", "lessons/ip_assistant_migration/samples/ecommerce_ok.md", "--output", "{WORK}/ok/result.json"],
    "output": "{WORK}/ok/result.json"
  },
  "failure": {
    "argv": ["python", "lessons/ip_assistant_migration/case_doc001_migration.py", "--scenario", "ecommerce", "--input", "lessons/ip_assistant_migration/samples/ecommerce_bad.md", "--output", "{WORK}/bad/result.json"],
    "output": "{WORK}/bad/result.json"
  }
}

跑法：
  python case_doc001_migration.py --demo
  python case_doc001_migration.py --scenario ecommerce --input samples/ecommerce_ok.md --output /tmp/out/result.json
"""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile


VALID_SCENARIOS = ("auto", "doc001", "ecommerce", "erp_quote", "bidding", "store_ticket")
VALID_REVIEW_STATUS = ("已核对", "待核对")

ECOMMERCE_FORBIDDEN_WORDS = (
    "最安全",
    "最顶级",
    "全网第一",
    "永久不生锈",
    "绝对零析出",
    "100%有效",
    "零添加",
    "护胃",
    "养胃",
    "提高免疫力",
)

STORE_HIGH_RISK_WORDS = (
    "异物",
    "头发",
    "虫子",
    "腹泻",
    "拉肚子",
    "过敏",
    "退一赔三",
    "12315",
    "市场监管",
    "投诉",
    "退款",
    "赔付",
)

ERP_MIN_MARGIN_PCT = 18.0

SAMPLE_OK_DOC = """# 行业资料摘要：冷链温控台账核对
选题 ID：DOC001
审核状态：已核对
来源部门：质控组
"""

SAMPLE_PENDING_DOC = """# 行业资料摘要：季度采购合同待审
选题 ID：DOC002
审核状态：待核对
来源部门：采购组
"""

SCENARIO_SAMPLES: dict[str, tuple[str, str]] = {
    "doc001": (SAMPLE_OK_DOC, SAMPLE_PENDING_DOC),
    "ecommerce": (
        """# 304不锈钢双耳汤锅多平台上架草稿
文档编号：SKU-304-01
场景类型：ecommerce
CMA报告编号：CMA-2026-8841
活动价：159.00
保底价：129.00
详情卖点：食品接触用 06Cr19Ni10 不锈钢材质，符合 GB 4806.9-2023 标准，附第三方迁移量检测报告
""",
        """# 304不锈钢双耳汤锅大促改价草稿
文档编号：SKU-304-02
场景类型：ecommerce
CMA报告编号：CMA-2026-8841
活动价：19.90
保底价：129.00
详情卖点：全网最安全汤锅，永久不生锈，煲汤护胃提高免疫力
""",
    ),
    "erp_quote": (
        """# 海外客户法兰阀门采购询盘核价单
文档编号：RFQ-2026-108
场景类型：erp_quote
桌面ERP回执：ERP-VERIFIED-9021
测算毛利率：22.5
主管特批：无特批
""",
        """# 海外客户紧固件急单询盘核价单
文档编号：RFQ-2026-109
场景类型：erp_quote
桌面ERP回执：ERP-VERIFIED-9022
测算毛利率：12.4
主管特批：无特批
""",
    ),
    "bidding": (
        """# 教室照明改造项目投标技术取证单
文档编号：BID-2026-042
场景类型：bidding
引用标准号：GB 40070-2021
公示查证状态：现行
资质有效期至：2027-06-30
开标日期：2026-11-15
""",
        """# 办公照明采购项目投标技术取证单
文档编号：BID-2026-043
场景类型：bidding
引用标准号：GB/T 9473-2008
公示查证状态：已废止
资质有效期至：2026-05-01
开标日期：2026-11-15
""",
    ),
    "store_ticket": (
        """# 周末双人餐团购核销与停车咨询工单
文档编号：TKT-2026-519
场景类型：store_ticket
来源后台：大众点评
顾客原文：请问周末双人团购券晚上八点到店还能核销吗？门口好不好停车？
""",
        """# 外卖打包洒漏及食安退赔投诉工单
文档编号：TKT-2026-520
场景类型：store_ticket
来源后台：美团外卖
顾客原文：汤盒打包洒了一半，而且菜里吃出疑似塑料异物，要求立刻退款并按规定赔付！
""",
    ),
}


def _extract_field(text: str, labels: tuple[str, ...], required: bool = True) -> str:
    pattern = r"^(?:" + "|".join(re.escape(lb) for lb in labels) + r")[：:]\s*(.+?)\s*$"
    match = re.search(pattern, text, flags=re.M)
    if not match:
        if required:
            raise ValueError(f"文档缺少必填字段：{' / '.join(labels)}")
        return ""
    return match.group(1).strip()


def _extract_header_and_id(text: str, source_name: str) -> tuple[str, str]:
    title_match = re.search(r"^#\s+(.+)$", text, flags=re.M)
    id_match = re.search(r"^(?:选题\s*ID|文档编号)[：:]\s*([A-Za-z0-9_-]+)\s*$", text, flags=re.M)
    if not title_match or not id_match:
        raise ValueError(f"文档缺少标题（# ...）或 选题 ID / 文档编号：{source_name}")
    return title_match.group(1).strip(), id_match.group(1).strip()


def detect_scenario(text: str, requested: str = "auto") -> str:
    """确定迁移场景：显式指定优先，否则读取文档中的 `场景类型：`，缺省回退 `doc001`。"""
    if requested != "auto":
        if requested not in VALID_SCENARIOS:
            raise ValueError(f"未知场景类型：{requested}")
        return requested
    declared = _extract_field(text, ("场景类型",), required=False)
    if not declared:
        return "doc001"
    if declared not in VALID_SCENARIOS or declared == "auto":
        raise ValueError(f"文档声明了不支持的场景类型：{declared}")
    return declared


def parse_document(path: Path) -> dict:
    """解析默认 DOC001 行业资料 Markdown，提取通用身份字段与 `review_status`。"""
    text = path.read_text(encoding="utf-8")
    title, topic_id = _extract_header_and_id(text, path.name)
    review_match = re.search(r"^审核状态[：:]\s*(\S+)\s*$", text, flags=re.M)
    if not review_match or review_match.group(1) not in VALID_REVIEW_STATUS:
        raise ValueError("文档缺少合法的「审核状态」（仅允许：已核对 / 待核对）")
    owner = _extract_field(text, ("来源部门",), required=False) or "未标注"
    return {
        "topic_id": topic_id,
        "title": title,
        "domain": "documents",
        "scenario": "doc001",
        "review_status": review_match.group(1),
        "source_owner": owner,
        "source_ref": path.name,
    }


def require_document_review(item: dict) -> None:
    """默认 DOC001 准入规则：仅允许「已核对」资料进入加工与写盘，其余必须阻断且不留产物。"""
    if item.get("domain") == "documents" and item.get("review_status") != "已核对":
        raise ValueError(f"document needs human review before processing (status={item.get('review_status')})")


def parse_and_validate_ecommerce(text: str, source_name: str) -> tuple[dict, str]:
    """场景 1：电商多平台上架合规巡检与后台草稿核验。"""
    title, topic_id = _extract_header_and_id(text, source_name)
    cma_report_no = _extract_field(text, ("CMA报告编号",))
    sale_raw = _extract_field(text, ("活动价",))
    floor_raw = _extract_field(text, ("保底价",))
    detail_copy = _extract_field(text, ("详情卖点",))

    if not re.match(r"^CMA-\d{4}-\d{3,}$", cma_report_no):
        raise ValueError(f"缺少有效的第三方 CMA 检测报告编号：{cma_report_no}")
    try:
        sale_price = round(float(sale_raw), 2)
        floor_price = round(float(floor_raw), 2)
    except ValueError as exc:
        raise ValueError(f"活动价或保底价格式非法：{sale_raw} / {floor_raw}") from exc

    full_copy = f"{title} {detail_copy}"
    hit_words = [w for w in ECOMMERCE_FORBIDDEN_WORDS if w in full_copy]
    if hit_words:
        raise ValueError(f"上架前合规拦截：命中违规极限词或功效词 {hit_words}")
    if sale_price < floor_price:
        raise ValueError(f"上架前破价拦截：活动价 {sale_price:.2f} 低于保底价 {floor_price:.2f}")

    item = {
        "topic_id": topic_id,
        "title": title,
        "domain": "ecommerce",
        "scenario": "ecommerce",
        "cma_report_no": cma_report_no,
        "sale_price": sale_price,
        "floor_price": floor_price,
        "detail_copy": detail_copy,
        "source_ref": source_name,
    }
    draft = f"待上架草稿（停在人工发布前）：{title}｜活动价 ¥{sale_price:.2f}（检测报告 {cma_report_no} 已核验）。"
    return item, draft


def parse_and_validate_erp_quote(text: str, source_name: str) -> tuple[dict, str]:
    """场景 2：外贸/制造老桌面 ERP 询盘核价跨端交接。"""
    title, topic_id = _extract_header_and_id(text, source_name)
    erp_receipt_id = _extract_field(text, ("桌面ERP回执",))
    margin_raw = _extract_field(text, ("测算毛利率",))
    approval_status = _extract_field(text, ("主管特批",))

    if not erp_receipt_id.startswith("ERP-VERIFIED-"):
        raise ValueError(f"缺少已核实的原生桌面 ERP 库存回执：{erp_receipt_id}")
    try:
        gross_margin_pct = round(float(margin_raw.rstrip("%")), 2)
    except ValueError as exc:
        raise ValueError(f"测算毛利率数字格式非法：{margin_raw}") from exc

    if gross_margin_pct < ERP_MIN_MARGIN_PCT and approval_status != "已特批":
        raise ValueError(
            f"报价红线拦截：测算毛利率 {gross_margin_pct:.1f}% 低于 {ERP_MIN_MARGIN_PCT:.1f}% 红线且未获主管特批（当前={approval_status}）"
        )

    item = {
        "topic_id": topic_id,
        "title": title,
        "domain": "erp_quote",
        "scenario": "erp_quote",
        "erp_receipt_id": erp_receipt_id,
        "gross_margin_pct": gross_margin_pct,
        "approval_status": approval_status,
        "source_ref": source_name,
    }
    draft = (
        f"待发报价邮件草稿：{title}｜桌面回执 {erp_receipt_id}，"
        f"毛利率 {gross_margin_pct:.1f}%（特批状态：{approval_status}）。"
    )
    return item, draft


def parse_and_validate_bidding(text: str, source_name: str) -> tuple[dict, str]:
    """场景 3：招投标资质与公开标准多源取证。"""
    title, topic_id = _extract_header_and_id(text, source_name)
    standard_code = _extract_field(text, ("引用标准号",))
    standard_status = _extract_field(text, ("公示查证状态",))
    cert_valid_until = _extract_field(text, ("资质有效期至",))
    bid_open_date = _extract_field(text, ("开标日期",))

    try:
        cert_dt = date.fromisoformat(cert_valid_until)
        open_dt = date.fromisoformat(bid_open_date)
    except ValueError as exc:
        raise ValueError(f"资质有效期或开标日期不是合法的 YYYY-MM-DD 日期：{cert_valid_until} / {bid_open_date}") from exc

    if standard_status != "现行":
        raise ValueError(f"废标风险拦截：引用标准 {standard_code} 当前公示状态为「{standard_status}」，禁止直接封标")
    if cert_dt < open_dt:
        raise ValueError(f"资质过期拦截：证书有效期 {cert_valid_until} 早于开标日期 {bid_open_date}")

    item = {
        "topic_id": topic_id,
        "title": title,
        "domain": "bidding",
        "scenario": "bidding",
        "standard_code": standard_code,
        "standard_status": standard_status,
        "cert_valid_until": cert_valid_until,
        "bid_open_date": bid_open_date,
        "source_ref": source_name,
    }
    draft = (
        f"标书准入核验通过：{title}｜标准 {standard_code}（{standard_status}），"
        f"资质有效至 {cert_valid_until}（开标日 {bid_open_date}）。"
    )
    return item, draft


def parse_and_validate_store_ticket(text: str, source_name: str) -> tuple[dict, str]:
    """场景 4：连锁门店多后台客诉工单巡检与分级拦截。"""
    title, topic_id = _extract_header_and_id(text, source_name)
    platform_source = _extract_field(text, ("来源后台",))
    customer_text = _extract_field(text, ("顾客原文",))

    scan_text = f"{title} {customer_text}"
    hit_risks = [w for w in STORE_HIGH_RISK_WORDS if w in scan_text]
    if hit_risks:
        raise ValueError(
            f"高危客诉拦截（禁止自动拟稿回复）：命中敏感词 {hit_risks}，已转店长人工介入处理"
        )

    risk_level = "常规咨询"
    item = {
        "topic_id": topic_id,
        "title": title,
        "domain": "store_ticket",
        "scenario": "store_ticket",
        "platform_source": platform_source,
        "risk_level": risk_level,
        "customer_text": customer_text,
        "source_ref": source_name,
    }
    draft = f"待店长确认回复草稿（{platform_source}）：您好，门店周末团购券可正常核销，门口备有顾客停车位，欢迎到店。"
    return item, draft


def atomic_write_json(target: Path, payload: dict) -> None:
    """同目录临时文件 + os.replace 原子写盘，保证不会留下半截 JSON。"""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, target)


def run_migration(input_path: Path, output_path: Path, scenario: str = "auto") -> dict:
    """执行单份文档迁移：先解析并执行业务准入检查，通过后才原子写盘。"""
    if output_path.exists():
        raise ValueError(f"输出文件已存在，拒绝覆盖：{output_path}")
    text = input_path.read_text(encoding="utf-8")
    active_scenario = detect_scenario(text, requested=scenario)

    if active_scenario == "doc001":
        item = parse_document(input_path)
        require_document_review(item)
        draft_text = f"待审资料：{item['title']}（审核状态：{item['review_status']}）。"
    elif active_scenario == "ecommerce":
        item, draft_text = parse_and_validate_ecommerce(text, input_path.name)
    elif active_scenario == "erp_quote":
        item, draft_text = parse_and_validate_erp_quote(text, input_path.name)
    elif active_scenario == "bidding":
        item, draft_text = parse_and_validate_bidding(text, input_path.name)
    elif active_scenario == "store_ticket":
        item, draft_text = parse_and_validate_store_ticket(text, input_path.name)
    else:
        raise ValueError(f"未实现的迁移场景：{active_scenario}")

    digest = hashlib.sha256(
        json.dumps(item, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()
    result = {
        **item,
        "input_hash": digest,
        "draft_text": draft_text,
        "status": "verified",
        "published": False,
    }
    atomic_write_json(output_path, result)
    return result


def run_demo(selected_scenario: str = "auto") -> int:
    """在临时目录中演示默认 DOC001 与四大行业模板的成功路径（退出 0）和失败路径（退出 1 无产物）。"""
    scenarios = (
        ("doc001", "ecommerce", "erp_quote", "bidding", "store_ticket")
        if selected_scenario == "auto"
        else (selected_scenario,)
    )
    with tempfile.TemporaryDirectory(prefix="cua_w16_migration_") as tmp_str:
        tmp = Path(tmp_str)
        for name in scenarios:
            ok_sample, bad_sample = SCENARIO_SAMPLES[name]
            ok_doc = tmp / f"{name}_ok.md"
            bad_doc = tmp / f"{name}_bad.md"
            ok_doc.write_text(ok_sample, encoding="utf-8")
            bad_doc.write_text(bad_sample, encoding="utf-8")

            ok_out = tmp / name / "ok" / "result.json"
            res = run_migration(ok_doc, ok_out, scenario=name)
            print(f"[ok][{name}] 成功路径通过：{res['topic_id']} → {ok_out.name}")

            bad_out = tmp / name / "bad" / "result.json"
            try:
                run_migration(bad_doc, bad_out, scenario=name)
            except ValueError as exc:
                assert not bad_out.exists()
                print(f"[block][{name}] 失败路径按预期阻断：{exc}（产物存在={bad_out.exists()}）")
            else:
                raise AssertionError(f"场景 {name} 的违规样本应当被阻断，但意外通过了")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="W16 非自媒体跨业务迁移双路径参考样板（DOC001 + 四大行业模板）")
    parser.add_argument("--demo", action="store_true", help="在临时目录演示成功与失败双路径")
    parser.add_argument(
        "--scenario",
        choices=VALID_SCENARIOS,
        default="auto",
        help="指定业务场景（默认 auto 按文档内 `场景类型：` 识别，缺省回退 doc001）",
    )
    parser.add_argument("--input", type=Path, help="输入文档 Markdown 路径")
    parser.add_argument("--output", type=Path, help="成功时写入的结果 JSON 路径")
    args = parser.parse_args(argv)

    if args.demo:
        return run_demo(args.scenario)
    if not args.input or not args.output:
        parser.error("请提供 --demo，或同时提供 --input 与 --output")
    try:
        result = run_migration(args.input, args.output, scenario=args.scenario)
    except Exception as exc:
        print(f"[停] {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
