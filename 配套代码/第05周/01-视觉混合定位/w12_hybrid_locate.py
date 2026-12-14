"""W12 · 混合定位：先元素、失败回退真实像素锚点视觉定位 —— 含「置灰按钮」与「双标记歧义阻断」。

三层局限回顾（速查表第一节）：
  通用模型猜坐标会偏 → grounding 专测遇到陌生界面也会失手 → 就算位置框得再准，
  仍存在**视觉语义盲区（拿不到 enabled / value / role 等控件状态）**——置灰按钮就是典型演示。

混合决策（本文件的主角 smart_locate）：
  ① 先查元素树：拿得到 → 连状态一起拿（能不能点一眼可见；置灰直接保留并由上层阻断，不换视觉绕过）
  ② 元素树里没有（自绘界面）→ 回退视觉定位：对真实图像执行像素锚点连通域扫描，
     唯一命中才返回 (x, y, w, h)；0 个命中抛 VisualAnchorNotFound，>=2 个命中抛 AmbiguousVisualTarget
  ③ 状态未知怎么办：点了之后校验（W14），或信息不全时停下问人（W16 澄清回合）

跑法（--demo 本地使用 Pillow 生成真实内存画布演示四类场景）：
  python w12_hybrid_locate.py --demo

依赖见同目录 requirements.txt（Pillow；建议在 .venv 中安装）。真实桌面/视觉模型路可替换为
dogtail/uiautomation 与课程基线视觉适配层（如 deepseek-flash）。
"""
from __future__ import annotations

import argparse
from collections import deque
import sys

from PIL import Image, ImageDraw


class ElementNotFound(Exception):
    """元素树里没有这个控件——自绘界面的正常情况，允许回退到视觉定位。"""


class VisualAnchorNotFound(Exception):
    """视觉扫描未找到目标锚点，必须停手报告。"""


class AmbiguousVisualTarget(Exception):
    """视觉扫描命中多个候选锚点（歧义），严禁猜测点击。"""


# ── 仿真元素树：包含正常按钮与置灰按钮 ──────────────────────────────────

DEMO_TREE = {
    "保存": {"role": "button", "enabled": True, "bbox": (400, 400, 80, 32)},
    "提交": {"role": "button", "enabled": False, "bbox": (500, 400, 80, 32)},
}

DEFAULT_ANCHOR_RGB = (31, 113, 222)  # 与贯穿项目 browser.py .anchor rgb(31, 113, 222) 一致


def make_demo_canvas(anchors: list[tuple[int, int, int, int]], *, color: tuple[int, int, int] = DEFAULT_ANCHOR_RGB) -> Image.Image:
    """生成带真实像素锚点的 RGB 画布（每个 anchor 为 (x, y, w, h)）。"""
    img = Image.new("RGB", (800, 500), (248, 250, 252))
    draw = ImageDraw.Draw(img)
    for x, y, w, h in anchors:
        draw.rectangle([x, y, x + w - 1, y + h - 1], fill=color)
    return img


def find_pixel_anchors(
    image: Image.Image,
    target_rgb: tuple[int, int, int] = DEFAULT_ANCHOR_RGB,
    *,
    tolerance: int = 12,
    min_pixels: int = 25,
) -> list[tuple[int, int, int, int]]:
    """扫描真实图像中匹配 target_rgb 的连通像素块，返回所有候选用 (x, y, w, h) 表示。"""
    rgb_img = image.convert("RGB")
    width, height = rgb_img.size
    pixels = rgb_img.load()
    tr, tg, tb = target_rgb

    def matches(x: int, y: int) -> bool:
        r, g, b = pixels[x, y]
        return abs(r - tr) <= tolerance and abs(g - tg) <= tolerance and abs(b - tb) <= tolerance

    visited = bytearray(width * height)
    boxes: list[tuple[int, int, int, int]] = []

    for y in range(height):
        row_offset = y * width
        for x in range(width):
            idx = row_offset + x
            if visited[idx] or not matches(x, y):
                continue
            visited[idx] = 1
            queue = deque([(x, y)])
            min_x = max_x = x
            min_y = max_y = y
            count = 0
            while queue:
                cx, cy = queue.popleft()
                count += 1
                if cx < min_x:
                    min_x = cx
                if cx > max_x:
                    max_x = cx
                if cy < min_y:
                    min_y = cy
                if cy > max_y:
                    max_y = cy
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < width and 0 <= ny < height:
                        nidx = ny * width + nx
                        if not visited[nidx] and matches(nx, ny):
                            visited[nidx] = 1
                            queue.append((nx, ny))
            if count >= min_pixels:
                boxes.append((min_x, min_y, max_x - min_x + 1, max_y - min_y + 1))

    boxes.sort()
    return boxes


def locate_by_element(name: str, tree: dict) -> dict:
    """元素路（W5 的套路）：拿位置连状态一起拿。真路换 dogtail/uiautomation。"""
    node = tree.get(name)
    if node is None:
        raise ElementNotFound(f"元素树里没有「{name}」")
    return {
        "via": "element",
        "bbox": node["bbox"],
        "role": node["role"],
        "enabled": node["enabled"],
    }


def locate_by_vision(
    name: str,
    image: Image.Image,
    *,
    target_rgb: tuple[int, int, int] = DEFAULT_ANCHOR_RGB,
    tolerance: int = 12,
    min_pixels: int = 25,
) -> dict:
    """视觉路：对真实画布执行像素锚点扫描；唯一命中返回 bbox，0 命中或 >=2 命中阻断。"""
    boxes = find_pixel_anchors(image, target_rgb, tolerance=tolerance, min_pixels=min_pixels)
    if not boxes:
        raise VisualAnchorNotFound(f"视觉扫描未找到「{name}」对应锚点（RGB={target_rgb}）")
    if len(boxes) > 1:
        raise AmbiguousVisualTarget(f"视觉扫描为「{name}」命中 {len(boxes)} 个锚点（歧义阻断）：{boxes}")
    return {"via": "vision", "bbox": boxes[0], "enabled": "未知"}


def smart_locate(
    name: str,
    tree: dict,
    *,
    image: Image.Image | None = None,
    target_rgb: tuple[int, int, int] = DEFAULT_ANCHOR_RGB,
) -> dict:
    """混合定位：优先元素、仅元素不存在时才回退视觉，置灰等状态异常不靠换路绕过。"""
    try:
        found = locate_by_element(name, tree)
        print(f"[element] 「{name}」role={found['role']} enabled={found['enabled']} bbox={found['bbox']}")
        return found
    except ElementNotFound as exc:
        if image is None:
            raise VisualAnchorNotFound(f"{exc}，且未提供视觉回退截图") from exc
        print(f"[fallback] {exc} → 回退视觉像素锚点扫描")
        found = locate_by_vision(name, image, target_rgb=target_rgb)
        print(f"[vision] 「{name}」bbox={found['bbox']}（状态{found['enabled']}：点没点上要靠动作后校验，W14）")
        return found


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="W12 混合定位 demo：先元素、失败回退真实像素锚点扫描")
    parser.add_argument("--demo", action="store_true", help="跑四个典型场景（正常/置灰/自绘单锚点/双锚点阻断）")
    args = parser.parse_args(argv)
    if not args.demo:
        print("[skip] 真路需接入桌面无障碍树与截图；先跑 --demo 看元素优先与像素锚点回退。")
        return 0

    print("── 场景 1：普通按钮（元素路直取，连状态）──")
    r = smart_locate("保存", DEMO_TREE)
    assert r["via"] == "element" and r["enabled"] is True

    print("\n── 场景 2：置灰按钮（视觉语义盲区的现场演示）──")
    r = smart_locate("提交", DEMO_TREE)
    if r["enabled"] is False:
        print("  → 元素树一眼看出 enabled=False：不该点，且禁止回退视觉绕过。")

    print("\n── 场景 3：自绘控件（元素树没有 → 真实像素锚点扫描）──")
    single_canvas = make_demo_canvas([(620, 380, 60, 60)])
    r = smart_locate("圆形旋钮", DEMO_TREE, image=single_canvas)
    assert r["via"] == "vision" and r["bbox"] == (620, 380, 60, 60)

    print("\n── 场景 4：双锚点歧义（必须阻断，不要猜测点击）──")
    dup_canvas = make_demo_canvas([(120, 200, 40, 40), (620, 380, 40, 40)])
    try:
        smart_locate("圆形旋钮", DEMO_TREE, image=dup_canvas)
    except AmbiguousVisualTarget as exc:
        print(f"  → [block] {exc}")

    print("\n[ok] 四场景演示完：优先元素、置灰不绕过、单锚点精准回退、双锚点严格阻断。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
