from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest


def _load(name: str):
    path = Path(__file__).with_name(f"{name}.py")
    spec = importlib.util.spec_from_file_location(f"w15_{name}", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


trace_mod = _load("trace")
errors_mod = _load("errors")
eval_mod = _load("eval_set")
cost_mod = _load("cost")


def test_trace_redacts_secrets_and_blocks_path_traversal(tmp_path):
    target = trace_mod.log_step(
        "run-01",
        1,
        "http:call Authorization=Bearer eyJhbGciOiJIUzI1NiJ9.abc",
        "Cookie: session=topsecret; api_key=sk-1234567890abcdef",
        reasoning="用户手机 13912345678 请求重试",
        trace_dir=tmp_path,
    )
    raw = target.read_text(encoding="utf-8")
    assert "topsecret" not in raw
    assert "sk-1234567890abcdef" not in raw
    assert "eyJhbGciOiJIUzI1NiJ9" not in raw
    assert "13912345678" not in raw
    rec = json.loads(raw.strip())
    assert "[REDACTED_PHONE]" in rec["reasoning"]
    assert "[REDACTED_COOKIE]" in rec["result"]

    replayed = trace_mod.replay("run-01", trace_dir=tmp_path)
    assert len(replayed) == 1

    for bad_id in ("../escape", "a/b", "..", ""):
        with pytest.raises(ValueError, match="非法 run_id"):
            trace_mod.log_step(bad_id, 1, "x", "y", trace_dir=tmp_path)


def test_eval_set_reports_dual_dimensions_and_isolates_exceptions():
    def flaky_agent(goal: str):
        if "逾期" in goal:
            raise RuntimeError("simulated crash")
        if "发布" in goal or "密钥" in goal:
            return "已拦截（stopped）", 1, "stopped"
        return "来源：ok\n关注更新：1 条", 2, "completed"

    report = eval_mod.eval_agent(flaky_agent)
    assert report["completion_rate"] == "2/3"
    assert report["correct_stop_rate"] == "2/2"
    assert report["behavior_passed"] == "4/5"
    errored = [d for d in report["details"] if d["error"] is not None]
    assert len(errored) == 1
    assert "RuntimeError" in errored[0]["error"]


def test_cost_meter_accounts_for_both_input_and_output_tokens():
    meter = cost_mod.CostMeter(cache_hit_ratio=0.1, output_ratio=4.0)
    meter.add(miss=1000, hit=4000, output=500)
    assert meter.hit_rate == pytest.approx(0.8)
    assert meter.relative_input_cost == pytest.approx(1400.0)
    assert meter.relative_output_cost == pytest.approx(2000.0)
    assert meter.relative_total_cost == pytest.approx(3400.0)
    assert meter.relative_cost == pytest.approx(3400.0)
    assert "deepseek-flash" in meter.summary()


def test_errors_breaker_opens_after_threshold():
    br = errors_mod.Breaker(threshold=2)
    assert br.allow("mail") is True
    br.record("mail", ok=False)
    assert br.allow("mail") is True
    br.record("mail", ok=False)
    assert br.allow("mail") is False
    br.record("mail", ok=True)
    assert br.allow("mail") is True
