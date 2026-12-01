from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


MODULE_PATH = Path(__file__).with_name("w12_hybrid_locate.py")
SPEC = importlib.util.spec_from_file_location("w12_hybrid_locate", MODULE_PATH)
module = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(module)


def test_element_route_wins_and_preserves_disabled_state():
    # 即使传入画布，只要元素树命中（包括置灰按钮），也绝不走视觉绕过
    canvas = module.make_demo_canvas([(500, 400, 80, 32)])
    res = module.smart_locate("提交", module.DEMO_TREE, image=canvas)
    assert res["via"] == "element"
    assert res["enabled"] is False
    assert res["bbox"] == (500, 400, 80, 32)


def test_vision_fallback_scans_real_pixel_anchor_bbox():
    canvas = module.make_demo_canvas([(140, 220, 50, 30)])
    res = module.smart_locate("自绘旋钮", module.DEMO_TREE, image=canvas)
    assert res["via"] == "vision"
    assert res["bbox"] == (140, 220, 50, 30)
    assert res["enabled"] == "未知"


def test_vision_blocks_duplicate_anchors_as_ambiguous():
    canvas = module.make_demo_canvas([(60, 80, 30, 30), (300, 200, 30, 30)])
    with pytest.raises(module.AmbiguousVisualTarget, match="命中 2 个锚点"):
        module.smart_locate("自绘旋钮", module.DEMO_TREE, image=canvas)


def test_vision_blocks_missing_anchor_or_color_mismatch():
    blank_canvas = module.make_demo_canvas([])
    with pytest.raises(module.VisualAnchorNotFound):
        module.smart_locate("自绘旋钮", module.DEMO_TREE, image=blank_canvas)

    red_canvas = module.make_demo_canvas([(100, 100, 40, 40)], color=(220, 38, 38))
    with pytest.raises(module.VisualAnchorNotFound):
        module.smart_locate("自绘旋钮", module.DEMO_TREE, image=red_canvas)
    # 同步修改视觉匹配颜色后恢复命中
    res = module.smart_locate("自绘旋钮", module.DEMO_TREE, image=red_canvas, target_rgb=(220, 38, 38))
    assert res["bbox"] == (100, 100, 40, 40)
