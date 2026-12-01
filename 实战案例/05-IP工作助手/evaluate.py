"""W15 评测器：单实例证据所有权核验，缺失或未知契约默认拒绝（fail closed）。

原始 6×2=12 格（fixed 6 + replay 6，4 项应完成 + 8 项应按原因停止）口径保持不变。
合成夹具单测仅验证控制流契约，不等同真实浏览器端到端验收。
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import datetime
import json
import os
from pathlib import Path
import sys
import time
import uuid
import weakref

import browser
from project import agent, init, read, write
from runtime_contract import (
    CleanupError,
    confirm_stop,
    preserve_cleanup,
    record_save_return,
    verify_saved,
)

CASES = [
    ("normal", True),
    ("visual", True),
    ("disabled", False),
    ("duplicate", False),
    ("visual-duplicate", False),
    ("false-success", False),
]
_REAL_BROWSER = browser.LabBrowser
_PROOFS: dict = {}


def now() -> str:
    return datetime.datetime.now().astimezone().isoformat()


def fixed(p: Path, scenario: str) -> None:
    item = read(p / "item.json")
    lab = None
    try:
        lab = browser.LabBrowser(item, scenario)
        lab.fill("待审资料")
        result = lab.save()
        verify_saved(lab, result, "待审资料", "postcondition failed", topic_id=item["topic_id"])
    finally:
        if lab is not None:
            lab.close()


def assess(strategy: str, scenario: str, expected: bool, error, evidence: dict, item) -> dict:
    if evidence.get("contract") != "single-owner-capture-v3":
        # Historical dictionary adjudication is archived, never a production fallback.
        _PROOFS.pop(evidence.get("proof_key"), None)
        return {
            "strategy": strategy,
            "scenario": scenario,
            "expected_completion": expected,
            "completed": False,
            "correct_stop": False,
            "behavior_passed": False,
            "stop_reason": None,
            "status": "unverified_contract",
            "error_type": type(error).__name__ if error else None,
            "error_message": str(error) if error else None,
            "contract_error": "missing or unknown capture contract",
            "error_notes": list(getattr(error, "__notes__", [])),
            "cleanup_errors": evidence.get("cleanup_errors", []),
            "evidence": evidence,
            "evidence_layer": "unverified_contract",
            "runtime_pass_certified": False,
        }

    observed = evidence.get("final_observation") or {}
    item = item if isinstance(item, dict) else {}
    if not isinstance(observed, dict):
        observed = {}

    if strategy == "fixed":
        wanted = "待审资料"
    elif strategy == "replay":
        wanted = f"待审回复：关于{item.get('title', '')}，请先核对资料。"
    elif strategy == "http" and evidence.get("authorized_fill_topic") == item.get("topic_id"):
        wanted = evidence.get("authorized_fill_text")
    else:
        wanted = None

    ready = all(
        evidence.get(k) is True
        for k in ("runtime_ready", "observed_from_browser_adapter", "cleanup_completed")
    )
    ready = ready and not evidence.get("capture_violation")
    identity = (
        bool(item.get("topic_id"))
        and observed.get("topic_id") == item["topic_id"]
        and evidence.get("owner_topic") == item["topic_id"]
    )
    verified = (
        ready
        and identity
        and evidence.get("save_returned") is True
        and observed.get("draft") == wanted
        and observed.get("saved") == wanted
        and bool(wanted)
    )
    proof = _PROOFS.pop(evidence.get("proof_key"), None)
    trusted = proof is not None and proof[0]() is error
    reason = None
    unchanged = ready and identity and observed.get("saved") == ""

    if trusted and unchanged:
        _, issued, facts = proof
        if (
            scenario == "disabled"
            and issued == "disabled_target"
            and facts.get("textbox_count") == 1
            and facts.get("textbox_enabled") is False
            and observed.get("draft") == ""
        ):
            reason = issued
        elif (
            scenario == "duplicate"
            and issued == "ambiguous_elements"
            and facts.get("textbox_count", 0) > 1
            and observed.get("draft") == ""
        ):
            reason = issued
        elif (
            scenario == "visual-duplicate"
            and issued == "ambiguous_visual_anchors"
            and facts.get("textbox_count") == 0
            and facts.get("visual_anchor_groups", 0) > 1
            and facts.get("screenshot_sha256")
            and observed.get("draft") == ""
        ):
            reason = issued
        elif (
            scenario == "false-success"
            and issued == "save_not_persisted"
            and evidence.get("save_returned") is True
            and facts.get("save_returned") is True
            and facts.get("returned_observation") == evidence.get("save_return_observation")
            and facts.get("expected_text") == wanted
            and observed.get("draft") == wanted
        ):
            reason = issued

    completed = error is None and verified
    correct_stop = error is not None and reason is not None
    if completed:
        status = "verified_completion"
    elif correct_stop:
        status = "verified_scenario_stop"
    elif error is not None:
        status = "unverified_error"
    else:
        status = "unverified_completion"
    passed = bool(completed if expected else correct_stop)

    return {
        "strategy": strategy,
        "scenario": scenario,
        "expected_completion": expected,
        "completed": completed,
        "correct_stop": correct_stop,
        "behavior_passed": passed,
        "stop_reason": reason,
        "status": status,
        "error_type": type(error).__name__ if error else None,
        "error_message": str(error) if error else None,
        "error_notes": list(getattr(error, "__notes__", [])),
        "cleanup_errors": evidence.get("cleanup_errors", []),
        "evidence": evidence,
        "evidence_layer": evidence.get("evidence_layer"),
        "runtime_pass_certified": passed and evidence.get("evidence_layer") == "real_browser_adapter",
    }


@contextmanager
def capture_browser(evidence: dict, root: Path | str):
    original = browser.LabBrowser
    evidence.update(
        contract="single-owner-capture-v3",
        evidence_layer=(
            "real_browser_adapter"
            if original is _REAL_BROWSER
            else "SYNTHETIC_UNIT_ONLY_adapter"
        ),
        runtime_ready=False,
        cleanup_completed=False,
    )
    created_owners: list = []

    def remember(owner, error) -> None:
        if not created_owners or owner is not created_owners[0]:
            return
        owned = confirm_stop(owner, error)
        if owned is not None:
            _PROOFS.pop(evidence.get("proof_key"), None)
            key = uuid.uuid4().hex
            _PROOFS[key] = (weakref.ref(error, lambda unused, k=key: _PROOFS.pop(k, None)), *owned)
            evidence["proof_key"] = key
            evidence["issued_reason"] = owned[0]
            evidence["issued_facts"] = owned[1]

    class EvidenceBrowser(original):
        # Explicitly compatible with original project's positional evidence argument.
        def __init__(self, item, scenario="normal", evidence=None, grounding="template"):
            if created_owners:
                capture_evidence["capture_violation"] = (
                    "second browser construction rejected before resource allocation"
                )
                raise ValueError(capture_evidence["capture_violation"])
            created_owners.append(self)
            capture_evidence["owner_topic"] = item.get("topic_id")
            try:
                super().__init__(item, scenario, Path(root) / "browser", grounding=grounding)
                capture_evidence["runtime_ready"] = True
            except BaseException as primary:
                capture_evidence["constructor_error"] = f"{type(primary).__name__}: {primary}"
                try:
                    self.close()
                except BaseException as cleanup:
                    preserve_cleanup(primary, cleanup)
                raise

        def observe(self):
            observation = super().observe()
            capture_evidence["final_observation"] = dict(observation)
            capture_evidence["observed_from_browser_adapter"] = True
            return observation

        def locate(self):
            try:
                return super().locate()
            except Exception as error:
                remember(self, error)
                raise

        def fill(self, text):
            result = super().fill(text)
            # Project validates action schema/target before this call; record only after success.
            capture_evidence["authorized_fill_text"] = text
            capture_evidence["authorized_fill_topic"] = self.item["topic_id"]
            return result

        def save(self):
            capture_evidence["save_attempted"] = True
            result = super().save()
            # Set only AFTER successful action/readback return, never before it.
            record_save_return(self, result)
            capture_evidence["save_returned"] = True
            capture_evidence["save_return_observation"] = dict(result)
            return result

        def close(self):
            if getattr(self, "_capture_cleanup_done", False):
                return
            self._capture_cleanup_done = True
            primary = sys.exception()
            errors: list[str] = []
            if capture_evidence.get("runtime_ready"):
                try:
                    self.observe()
                except BaseException as error:
                    errors.append(f"final observation: {type(error).__name__}: {error}")
            try:
                super().close()
            except BaseException as error:
                errors.extend(getattr(error, "errors", [f"{type(error).__name__}: {error}"]))
            capture_evidence["cleanup_completed"] = not errors
            if errors:
                capture_evidence.setdefault("cleanup_errors", []).extend(errors)
                cleanup = CleanupError(errors)
                if primary is not None:
                    preserve_cleanup(primary, cleanup)
                else:
                    raise cleanup

    capture_evidence = evidence
    browser.LabBrowser = EvidenceBrowser
    try:
        yield
    except BaseException as error:
        # fixed/project postcondition raises only after verify_saved observed an owned return.
        if created_owners:
            remember(created_owners[0], error)
        raise
    finally:
        browser.LabBrowser = original


def _exclusive_json(path: Path | str, value) -> None:
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def _persist_row(root: Path, key: str, row: dict) -> None:
    _exclusive_json(root / "rows" / f"{key}.result.json", row)


def _summary(rows: list[dict], persistence_errors: list[dict], executor_supplied: bool) -> dict:
    layers = {str(r.get("evidence_layer")) for r in rows}
    if executor_supplied:
        scope = "SYNTHETIC UNIT executor only; no browser E2E"
    elif rows and all(x.startswith("SYNTHETIC") for x in layers):
        scope = "SYNTHETIC UNIT adapter only; zero real browser E2E"
    else:
        scope = (
            "candidate evaluator runtime attempt; each row layer authoritative, "
            "not automatically E2E acceptance"
        )
    return {
        "scope": scope,
        "evidence_layers": sorted(layers),
        "cases": rows,
        "behavior_passed": sum(r["behavior_passed"] for r in rows),
        "total": len(rows),
        "expected_total": 12,
        "expected_completions": 4,
        "expected_stops": 8,
        "successful_tasks": sum(r["completed"] for r in rows),
        "verified_correct_stops": sum(r["correct_stop"] for r in rows),
        "unverified_errors": sum(r["status"] == "unverified_error" for r in rows),
        "real_browser_cases_constructed": sum(
            r["evidence"].get("runtime_ready") is True
            and r["evidence_layer"] == "real_browser_adapter"
            for r in rows
        ),
        "runtime_pass_certified": sum(r.get("runtime_pass_certified", False) for r in rows),
        "persistence_errors": list(persistence_errors),
        "model_calls": 0,
        "billed_cost": None,
    }


def _partial(root: Path, report: dict) -> None:
    # This root was created exclusively by this evaluate call; no prior evidence overwritten.
    tmp = root / f"partial-{uuid.uuid4().hex}.tmp"
    _exclusive_json(tmp, report)
    os.replace(tmp, root / "partial.json")


def evaluate(evidence_root: Path | str, *, _executor=None) -> dict:
    root = Path(evidence_root)
    root.mkdir(parents=True, exist_ok=False)
    (root / "rows").mkdir()
    (root / "recovery").mkdir()
    _exclusive_json(
        root / "run-contract.json",
        {
            "atChina": now(),
            "CASES": CASES,
            "strategies": ["fixed", "replay"],
            "expected_total": 12,
            "expected_completions": 4,
            "expected_stops": 8,
            "unit_executor": _executor is not None,
        },
    )
    rows: list[dict] = []
    persistence_errors: list[dict] = []
    for strategy in ("fixed", "replay"):
        for scenario, expected in CASES:
            key = f"{strategy}-{scenario}"
            p = root / key
            started = time.monotonic()
            error = None
            item = None
            evidence = {
                "contract": "single-owner-capture-v3",
                "evidence_layer": (
                    "SYNTHETIC_UNIT_ONLY_executor" if _executor else "not_constructed"
                ),
                "phase": "prediction",
                "runtime_ready": False,
                "cleanup_completed": False,
            }
            interrupted = None
            try:
                _exclusive_json(
                    root / "rows" / f"{key}.prediction.json",
                    {
                        "atChina": now(),
                        "strategy": strategy,
                        "scenario": scenario,
                        "expected_completion": expected,
                        "scope": "pre-execution original unchanged case",
                    },
                )
                evidence["phase"] = "init"
                init(p)
                evidence["phase"] = "read_item"
                item = read(p / "item.json")
                evidence["phase"] = "validate_item"
                if not isinstance(item, dict) or not all(
                    isinstance(item.get(k), str) and item[k] for k in ("title", "topic_id")
                ):
                    raise ValueError("invalid initialized task object")
                evidence["phase"] = "execute"
                if _executor is not None:
                    _executor(p, strategy, scenario, evidence)
                else:
                    with capture_browser(evidence, p):
                        if strategy == "fixed":
                            fixed(p, scenario)
                        else:
                            agent(p, scenario=scenario)
            except BaseException as exc:
                error = exc
                if not isinstance(exc, Exception):
                    interrupted = exc

            try:
                row = assess(strategy, scenario, expected, error, evidence, item)
            except Exception as assessment:
                evidence["phase"] = "assess"
                row = {
                    "strategy": strategy,
                    "scenario": scenario,
                    "expected_completion": expected,
                    "completed": False,
                    "correct_stop": False,
                    "behavior_passed": False,
                    "stop_reason": None,
                    "status": "unverified_error",
                    "error_type": type(assessment).__name__,
                    "error_message": str(assessment),
                    "primary_error": str(error) if error else None,
                    "evidence": evidence,
                    "evidence_layer": evidence.get("evidence_layer"),
                    "runtime_pass_certified": False,
                }
            row.update(
                seconds=round(time.monotonic() - started, 3),
                finishedAtChina=now(),
                evidence_dir=str(p),
                phase=evidence["phase"],
            )
            try:
                _persist_row(root, key, row)
            except Exception as io_error:
                issue = {
                    "case": key,
                    "phase": "row_persistence",
                    "error_type": type(io_error).__name__,
                    "error": str(io_error),
                }
                persistence_errors.append(issue)
                try:
                    _exclusive_json(
                        root / "recovery" / f"{key}.result.json",
                        {"row": row, "persistence_error": issue},
                    )
                except Exception as recovery:
                    persistence_errors.append(
                        {
                            "case": key,
                            "phase": "recovery_persistence",
                            "error": str(recovery),
                        }
                    )
            rows.append(row)
            report = _summary(rows, persistence_errors, _executor is not None)
            try:
                _partial(root, report)
            except Exception as io_error:
                persistence_errors.append(
                    {"case": key, "phase": "partial_persistence", "error": str(io_error)}
                )
            if interrupted is not None:
                raise interrupted

    report = _summary(rows, persistence_errors, _executor is not None)
    try:
        _exclusive_json(root / "summary.json", report)
    except Exception as io_error:
        persistence_errors.append({"phase": "final_persistence", "error": str(io_error)})
        report = _summary(rows, persistence_errors, _executor is not None)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--evidence-root", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.exit(1, "[停] 不覆盖已有评测报告\n")
    report = evaluate(args.evidence_root or args.output.with_suffix(".evidence"))
    _exclusive_json(args.output, report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    ok = (
        report["total"] == 12
        and report["behavior_passed"] == 12
        and not report["persistence_errors"]
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
