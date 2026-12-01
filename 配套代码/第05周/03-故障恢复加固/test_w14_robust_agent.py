from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


MODULE_PATH = Path(__file__).with_name("w14_robust_agent.py")
SPEC = importlib.util.spec_from_file_location("w14_robust_agent", MODULE_PATH)
module = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(module)


def test_diagnose_maps_known_and_unknown_symptoms():
    retryable, action = module.diagnose("ambiguous")
    assert retryable is False
    assert "W16 澄清回合" in action

    assert module.diagnose("not_loaded")[0] is True
    assert module.diagnose("unknown_symptom")[0] is False


def test_retry_call_recovers_transient_error_with_backoff_and_jitter():
    sleeps = []
    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise TimeoutError("slow page")
        return "saved"

    result = module.retry_call(flaky, attempts=3, base_delay=0.5, jitter=0.2, sleep_fn=sleeps.append)
    assert result == "saved"
    assert calls["n"] == 3
    assert len(sleeps) == 2
    assert 0.5 <= sleeps[0] <= 0.6
    assert 1.0 <= sleeps[1] <= 1.2


def test_retry_call_stops_immediately_on_deterministic_and_programming_errors():
    calls = {"n": 0}

    def bad_auth():
        calls["n"] += 1
        raise module.Deterministic("密码错误")

    with pytest.raises(module.Deterministic):
        module.retry_call(bad_auth, attempts=3, sleep_fn=lambda _: None)
    assert calls["n"] == 1

    calls["n"] = 0

    def code_bug():
        calls["n"] += 1
        raise ValueError("bad argument")

    with pytest.raises(ValueError):
        module.retry_call(code_bug, attempts=3, sleep_fn=lambda _: None)
    assert calls["n"] == 1


def test_retry_call_validates_attempts_and_human_delay_bounds():
    with pytest.raises(ValueError, match="attempts"):
        module.retry_call(lambda: "ok", attempts=0)
    with pytest.raises(ValueError, match="attempts"):
        module.retry_call(lambda: "ok", attempts=False)

    slept = []
    assert module.human_delay(False, sleep_fn=slept.append) == 0.0
    assert slept == []
    d = module.human_delay(True, mean=0.5, std=0.1, sleep_fn=slept.append)
    assert 0.05 <= d <= 0.8
    assert slept == [d]
