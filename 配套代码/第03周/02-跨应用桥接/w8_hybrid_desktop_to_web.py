"""第 3 周扩展 · 混合脚本：桌面取数 → 网页填单 → 截图存档（三段组合与失败隔离）。

扩展对照产出物（主线跨应用桥接见贯穿项目 `实战案例/05-IP工作助手/bridge.py`）：
  - 桌面段：桌面元素级（dogtail/AT-SPI 读 xpad 便签；读不到时可按第 2 周图像定位思路自行扩展）
  - 网页段：Playwright 填表单、点提交（本地静态表单，file:// 直接打开，不用起外部服务器）
  - 存档段：截图落工作目录 `outputs/w08/archive/`（可用 `--workdir`/`--archive` 指定），文件名带订单号
段与段优先**同进程传值**（能简单就别复杂）；网页段报错失败时把桌面成果写进中间 JSON，
`--resume` 续跑不用重取桌面段，这就是中间文件的合理用法。

跑法：
  .venv/bin/python w8_hybrid_desktop_to_web.py --demo              # 本地即可跑：桌面段用演示数据
  .venv/bin/python w8_hybrid_desktop_to_web.py                     # 容器里：xpad 便签取「订单号 金额」
  .venv/bin/python w8_hybrid_desktop_to_web.py --demo --break-web  # 网页段故意报错，看失败隔离
  .venv/bin/python w8_hybrid_desktop_to_web.py --resume            # 网页段修好后续跑：从中间 JSON 读回
  .venv/bin/python w8_hybrid_desktop_to_web.py --demo --headful    # 课堂演示：网页段开有头浏览器

说明：桌面真路（xpad + AT-SPI）需在隔离桌面容器内运行；`--demo` / 网页段 / 失败隔离可离线本地实测。
依赖：`.venv/bin/python -m pip install -r requirements.txt && .venv/bin/playwright install chromium`。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
from typing import Any

DEFAULT_WORKDIR = Path("outputs/w08")
ORDER_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def validate_order(data: Any) -> dict[str, str]:
    """校验跨段传递的订单字段，防止损坏 JSON 或非法 order_id 造成路径穿越。"""
    if not isinstance(data, dict):
        raise ValueError("中间文件或桌面取数结果必须是 JSON 对象")
    order_id = data.get("order_id")
    amount = data.get("amount")
    if not isinstance(order_id, str) or not ORDER_ID_RE.fullmatch(order_id):
        raise ValueError(f"非法 order_id：{order_id!r}（仅允许字母、数字、下划线和连字符）")
    if not isinstance(amount, (str, int, float)) or isinstance(amount, bool) or not str(amount).strip():
        raise ValueError(f"非法 amount：{amount!r}")
    return {"order_id": order_id, "amount": str(amount).strip()}


def resolve_archive_shot(archive_dir: Path, order_id: str) -> Path:
    """生成并校验截图存档路径，确保严格位于 archive_dir 内。"""
    if not ORDER_ID_RE.fullmatch(order_id):
        raise ValueError(f"非法 order_id：{order_id!r}（拒绝写入归档目录）")
    archive_root = archive_dir.resolve()
    shot = (archive_root / f"{order_id}.png").resolve()
    if not shot.is_relative_to(archive_root):
        raise ValueError(f"存档路径越界：{shot}")
    return shot


# ───────────────────────── 桌面段（取数） ─────────────────────────

def read_from_desktop_demo() -> dict[str, str]:
    """演示数据：结构与真路完全一致，本地无沙箱也能练三段合奏。"""
    return {"order_id": "A2026-0788", "amount": "328.00"}


def read_from_desktop_xpad() -> dict[str, str]:
    """真路：读沙箱 xpad 便签里的「订单号 金额」一行。

    与第 2 周桌面元素级定位思路一致（认控件属性，不依赖固定像素）：
    先在 xpad 贴一张便签，内容一行，如：A2026-0788 328.00
    """
    from dogtail.tree import root            # 惰性 import：本地没装 dogtail 不影响 --demo

    app = root.application("xpad")
    for node in app.findChildren(lambda n: n.roleName == "text"):
        text = (node.text or "").strip()
        if not text:
            continue
        parts = text.splitlines()[0].split()  # 首行 = 「订单号 金额」
        if len(parts) >= 2:
            return validate_order({"order_id": parts[0], "amount": parts[1]})
    raise RuntimeError("xpad 便签里没找到「订单号 金额」一行，请先填写一行后再运行")


# ───────────────────────── 网页段 + 存档段 ─────────────────────────

def make_local_form(workdir: Path) -> str:
    """在工作目录下生成本地静态测试表单，返回 file:// 地址（纯前端受理提示，用于练习填单与截图）。"""
    html = """<!doctype html><meta charset="utf-8"><title>报销录入（本地测试表单）</title>
<style>body{font-family:sans-serif;max-width:26em;margin:3em auto}label{display:block;margin:.8em 0}
#result{margin-top:1em;padding:.6em;background:#e8f5e9}</style>
<label>订单号 <input id="order"></label>
<label>金额 <input id="amount"></label>
<button id="submit">提交</button>
<div id="result" hidden></div>
<script>
document.getElementById("submit").onclick = () => {
  const o = document.getElementById("order").value, a = document.getElementById("amount").value;
  const r = document.getElementById("result");
  r.hidden = false; r.textContent = `已受理：订单 ${o} · 金额 ¥${a}`;
};
</script>"""
    workdir.mkdir(parents=True, exist_ok=True)
    path = workdir / "w8_form.html"
    path.write_text(html, encoding="utf-8")
    return path.resolve().as_uri()


def fill_web_form(
    order: dict[str, str],
    form_url: str,
    archive_dir: Path,
    bridge_path: Path,
    headful: bool = False,
) -> str | None:
    """网页段：Playwright 填单提交 + 截图存档；任一步异常返回 None，不抛给上层。

    失败隔离能保住前序成果：网页段报错失败时，桌面已读取的数据写入中间 JSON，
    修好后加 --resume 续跑，不用从头重新读取桌面。
    """
    validated = validate_order(order)
    archive_dir.mkdir(parents=True, exist_ok=True)
    shot = resolve_archive_shot(archive_dir, validated["order_id"])
    try:
        from playwright.sync_api import sync_playwright   # 惰性 import

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=not headful)
            try:
                page = browser.new_page()
                page.goto(form_url)
                page.get_by_label("订单号").fill(validated["order_id"])
                page.get_by_label("金额").fill(validated["amount"])
                page.get_by_role("button", name="提交").click()
                page.get_by_text("已受理").wait_for()      # 用 Playwright 自己的等待，别混裸 sleep
                page.screenshot(path=str(shot))
            finally:
                browser.close()
        return str(shot)
    except Exception as exc:  # noqa: BLE001  # 网页段异常兜底：报错时不丢失桌面取数结果
        print(f"[warn] 网页段失败，桌面数据已保住：{exc}")
        bridge_path.parent.mkdir(parents=True, exist_ok=True)
        bridge_path.write_text(json.dumps(validated, ensure_ascii=False), encoding="utf-8")
        print(f"[hint] 桌面成果已写 {bridge_path}，修好后加 --resume 续跑，不用重取桌面段")
        return None


# ───────────────────────── 主流程：三段合奏 ─────────────────────────

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="跨应用混合脚本：桌面取数 → 网页填单 → 截图存档")
    parser.add_argument("--demo", action="store_true", help="桌面段用演示数据（本地无沙箱可跑）")
    parser.add_argument("--resume", action="store_true", help="跳过桌面段，从中间 JSON 读回上次成果")
    parser.add_argument("--break-web", action="store_true", help="故意弄坏网页段，验证失败隔离")
    parser.add_argument("--headful", action="store_true", help="网页段开有头浏览器（课堂演示看得见）")
    parser.add_argument("--workdir", type=Path, default=DEFAULT_WORKDIR, help="工作目录（默认 outputs/w08）")
    parser.add_argument("--archive", type=Path, default=None, help="截图存档目录（默认 <workdir>/archive）")
    parser.add_argument("--bridge", type=Path, default=None, help="续跑中间 JSON 路径（默认 <workdir>/w8_bridge.json）")
    args = parser.parse_args(argv)

    workdir: Path = args.workdir
    archive_dir: Path = args.archive if args.archive is not None else workdir / "archive"
    bridge_path: Path = args.bridge if args.bridge is not None else workdir / "w8_bridge.json"

    # ── 桌面段：同进程拿到 dict（能同进程传变量，就别拆脚本、别上数据库）──
    if args.resume:
        if not bridge_path.is_file():
            print(f"[停] 没有可续跑的中间文件：{bridge_path}")
            return 1
        try:
            raw = json.loads(bridge_path.read_text(encoding="utf-8"))
            order = validate_order(raw)
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            print(f"[停] 中间文件无效或已损坏（{bridge_path}）：{exc}")
            return 1
        print(f"[ok] 桌面段跳过，从中间 JSON 续跑：{order}")
    else:
        try:
            raw_order = read_from_desktop_demo() if args.demo else read_from_desktop_xpad()
            order = validate_order(raw_order)
        except (ImportError, RuntimeError, ValueError) as exc:
            print(f"[停] 桌面段取数失败：{exc}")
            return 1
        print(f"[ok] 桌面段取到：{order}")

    # ── 网页段 + 存档段：函数内已做失败隔离，报错时不丢桌面成果 ──
    form_url = "file:///nonexistent/w8_form.html" if args.break_web else make_local_form(workdir)
    shot = fill_web_form(order, form_url, archive_dir=archive_dir, bridge_path=bridge_path, headful=args.headful)
    if shot:
        bridge_path.unlink(missing_ok=True)         # 全链成功，中间文件用完即清
        print(f"[ok] 已存档：{shot}")
        return 0
    print("[skip] 网页段没成，改天 --resume 重试")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
