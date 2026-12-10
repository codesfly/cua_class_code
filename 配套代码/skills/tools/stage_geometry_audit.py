#!/usr/bin/env python3
"""动态画板（16:9 横屏精选 / 9:16 竖屏）安全区与零压线几何审计脚本。

支持两种审计深度：
1. 默认静态结构预检（零浏览器依赖，毫秒级）：校验 HTML 文件可读、非空、未包含违规微信号导流明文，
   且包含画板必要容器或 `data-audit` 标记；
2. `--browser` 真实 Chromium 像素级审计（推荐出片前必跑）：逐幕切换步骤，测量所有 `[data-audit]`
   可见节点的真实 DOM 边界框，拦截越过安全区、压入底部字幕带、文字裁切溢出及卡片相互重叠碰撞。

退出码：0 表示审计通过；1 表示参数或文件错误；2 表示检出越界/溢出/碰撞问题。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

SPECS: dict[str, dict[str, int]] = {
    "16:9": {
        "width": 1920,
        "height": 1080,
        "safe_top": 90,
        "safe_left": 150,
        "safe_right": 1690,  # 右侧预留 230px 避让平台互动列
        "content_floor": 860,
        "sig_top": 876,
        "sig_bottom": 940,
    },
    "9:16": {
        "width": 1080,
        "height": 1920,
        "safe_top": 140,
        "safe_left": 72,
        "safe_right": 920,  # 右侧预留 160px 避让竖屏点赞头像列
        "content_floor": 1480,
        "sig_top": 1496,
        "sig_bottom": 1600,
    },
}

DIVERSION_PATTERNS = ("加微信", "加我微信", "微信号", "进粉丝群")


def static_precheck(html_path: Path) -> list[str]:
    text = html_path.read_text(encoding="utf-8-sig")
    issues: list[str] = []
    if len(text.strip()) < 80 or "<html" not in text.lower():
        issues.append("HTML 画板内容残缺，未检测到完整 <html> 文档结构")
    for word in DIVERSION_PATTERNS:
        if word in text:
            issues.append(f"画板 HTML 命中站外导流敏感词：{word}")
    if "data-audit" not in text and "recording-board" not in text and "__stageCount" not in text:
        issues.append("画板未包含 data-audit 审计标记或课程标准画板容器标识")
    return issues


def browser_geometry_audit(html_path: Path, ratio: str) -> list[str]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("未安装 playwright，请先在虚拟环境执行 pip install playwright && playwright install chromium") from exc

    spec = SPECS[ratio]
    issues: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": spec["width"], "height": spec["height"]})
        page.goto(html_path.resolve().as_uri() + "#play=1", wait_until="load")

        has_stepper = page.evaluate("() => typeof window.__stageCount === 'function' && typeof window.__stageGo === 'function'")
        total_steps = int(page.evaluate("() => window.__stageCount()")) if has_stepper else 1

        for step in range(max(1, total_steps)):
            if has_stepper:
                page.evaluate("(i) => window.__stageGo(i)", step)
                page.wait_for_timeout(60)

            boxes = page.evaluate(
                """() => {
                const items = [];
                document.querySelectorAll('[data-audit]').forEach((el) => {
                    const st = getComputedStyle(el);
                    if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity || '1') === 0) return;
                    const r = el.getBoundingClientRect();
                    if (r.width === 0 || r.height === 0) return;
                    items.push({
                        name: el.dataset.audit,
                        left: r.left, top: r.top, right: r.right, bottom: r.bottom,
                        sw: el.scrollWidth, cw: el.clientWidth,
                        sh: el.scrollHeight, ch: el.clientHeight,
                    });
                });
                return items;
            }"""
            )

            body_boxes: list[dict[str, object]] = []
            for b in boxes:
                name = str(b["name"])
                top, left, right, bottom = float(b["top"]), float(b["left"]), float(b["right"]), float(b["bottom"])
                sw, cw, sh, ch = int(b["sw"]), int(b["cw"]), int(b["sh"]), int(b["ch"])

                if name == "sig-bar":
                    if top < spec["sig_top"] - 1 or bottom > spec["sig_bottom"] + 1:
                        issues.append(f"step {step} sig-bar 纵向越界: [{top:.1f}, {bottom:.1f}]")
                    if left < spec["safe_left"] - 1 or right > spec["safe_right"] + 1:
                        issues.append(f"step {step} sig-bar 横向越界: [{left:.1f}, {right:.1f}]")
                    if sw > cw + 2:
                        issues.append(f"step {step} sig-bar 单行文字溢出: scrollW={sw} > clientW={cw}")
                    continue

                if top < spec["safe_top"] - 1:
                    issues.append(f"step {step} {name} 顶边越界: top={top:.1f} < {spec['safe_top']}")
                if left < spec["safe_left"] - 1:
                    issues.append(f"step {step} {name} 左边越界: left={left:.1f} < {spec['safe_left']}")
                if right > spec["safe_right"] + 1:
                    issues.append(f"step {step} {name} 右边侵入互动区: right={right:.1f} > {spec['safe_right']}")
                if name != "header":
                    if bottom > spec["content_floor"] + 1:
                        issues.append(f"step {step} {name} 底边侵入字幕带: bottom={bottom:.1f} > {spec['content_floor']}")
                    if sh > ch + 2 or sw > cw + 2:
                        issues.append(f"step {step} {name} 框内文字溢出: scroll=({sw},{sh}) > client=({cw},{ch})")
                    body_boxes.append(b)

            for i in range(len(body_boxes)):
                for j in range(i + 1, len(body_boxes)):
                    a, b = body_boxes[i], body_boxes[j]
                    ox = min(float(a["right"]), float(b["right"])) - max(float(a["left"]), float(b["left"]))
                    oy = min(float(a["bottom"]), float(b["bottom"])) - max(float(a["top"]), float(b["top"]))
                    if ox > 1 and oy > 1:
                        issues.append(f"step {step} 元素重叠碰撞: {a['name']} 与 {b['name']} ({ox:.1f}x{oy:.1f})")

        browser.close()
    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", type=Path, required=True, help="待审计的画板 HTML 路径")
    parser.add_argument("--ratio", choices=("16:9", "9:16"), default="16:9", help="画幅规格（默认 16:9）")
    parser.add_argument("--browser", action="store_true", help="启动 Headless Chromium 执行真实像素边界框审计")
    parser.add_argument("--json-out", type=Path, help="可选：将结构化审计回执写入指定 JSON 路径")
    args = parser.parse_args(argv)

    if not args.html.is_file():
        sys.stderr.write(f"[停] 找不到画板 HTML 文件：{args.html}\n")
        return 1

    issues = static_precheck(args.html)
    mode = "static"
    if args.browser:
        try:
            issues.extend(browser_geometry_audit(args.html, args.ratio))
            mode = "browser"
        except RuntimeError as exc:
            sys.stderr.write(f"[停] {exc}\n")
            return 1

    report = {
        "stage": args.html.name,
        "ratio": args.ratio,
        "mode": mode,
        "status": "verified" if not issues else "blocked",
        "issues_count": len(issues),
        "issues": issues,
    }
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 2 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
