"""W15 · 结构化脱敏轨迹 + 回放（教案 §2 的可跑版）。

runs.log 一行文字 → 每步一条结构化记录（JSONL），能回放。
「一份轨迹三用」：回放 debug / 换模型评测 / 沉淀经验——设计字段时想着这三个用途。

红线：
  1. 写入文件前自动脱敏：API Key、Bearer Token、Cookie、密码字段与手机号一律替换为占位符；
  2. run_id 严格白名单校验，防止路径穿越；
  3. 截图存路径不存 base64；输出目录通过 --trace-dir 指定（默认临时目录，不污染家目录或仓库）。

跑法：python trace.py [--trace-dir /tmp/my-traces]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
import tempfile
import time


DEFAULT_TRACE_DIR = Path(tempfile.gettempdir()) / "cua_w15_traces"
RUN_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")

_REDACTION_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bsk-[A-Za-z0-9_-]{8,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]+=*"), "Bearer [REDACTED_TOKEN]"),
    (re.compile(r"(?i)\b(Set-Cookie|Cookie)\s*:\s*[^\r\n]+"), r"\1: [REDACTED_COOKIE]"),
    (
        re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|auth[_-]?token|password|passwd|secret|sessionid)\s*([=:])\s*[^\s,;\"']+"),
        r"\1\2[REDACTED]",
    ),
    (re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), "[REDACTED_PHONE]"),
)


def redact_text(value: str | None) -> str | None:
    """脱敏密钥、Bearer Token、Cookie 与中国大陆手机号，避免敏感信息写入日志文件。"""
    if value is None:
        return None
    cleaned = str(value)
    for pattern, replacement in _REDACTION_RULES:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


def validate_run_id(run_id: str) -> str:
    """仅允许安全文件名字符，禁止路径分隔符与 '..' 穿越。"""
    if not isinstance(run_id, str) or ".." in run_id or not RUN_ID_PATTERN.fullmatch(run_id):
        raise ValueError(f"非法 run_id（禁止路径分隔符或特殊字符）：{run_id!r}")
    return run_id


def _trace_file(run_id: str, trace_dir: Path | None = None) -> Path:
    safe_id = validate_run_id(run_id)
    base = (Path(trace_dir) if trace_dir is not None else DEFAULT_TRACE_DIR).resolve()
    target = (base / f"{safe_id}.jsonl").resolve()
    if not target.is_relative_to(base):
        raise ValueError(f"轨迹路径越界：{target}")
    return target


def log_step(
    run_id: str,
    step: int,
    action: str,
    result: str,
    reasoning: str | None = None,
    shot: str | None = None,
    *,
    trace_dir: Path | None = None,
) -> Path:
    """一步一条结构化脱敏记录；reasoning 教学期记、量产可省；shot 只存路径。"""
    target = _trace_file(run_id, trace_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    rec: dict = {
        "ts": time.time(),
        "run_id": run_id,
        "step": step,
        "action": redact_text(action),
        "result": redact_text(result),
        "shot": redact_text(shot),
    }
    if reasoning is not None:
        rec["reasoning"] = redact_text(reasoning)
    with target.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return target


def replay(run_id: str, *, trace_dir: Path | None = None) -> list[dict]:
    """回放一轮：逐条打印脱敏后的动作 + 依据，定位翻车在哪一步、为什么。"""
    target = _trace_file(run_id, trace_dir)
    records: list[dict] = []
    for line in target.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        records.append(r)
        print(
            f"[{r['step']}] {r['action']} → {r['result']}"
            + (f"  ∵ {r['reasoning']}" if r.get("reasoning") else "")
        )
    return records


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="W15 结构化脱敏轨迹写入与回放")
    parser.add_argument("--trace-dir", type=Path, default=DEFAULT_TRACE_DIR, help="轨迹输出目录")
    parser.add_argument("--run-id", default=f"demo-{int(time.time())}", help="本次运行 ID")
    args = parser.parse_args(argv)

    log_step(args.run_id, 1, "collect:feeds", "✓2", reasoning="RSS 不需要登录，先收最稳的", trace_dir=args.trace_dir)
    log_step(args.run_id, 2, "collect:mail", "✗超时（Cookie: sid=secret123）", reasoning="会话可能过期，联系 13800138000", trace_dir=args.trace_dir)
    log_step(args.run_id, 3, "collect:mail(重试)", "✓4", reasoning="瞬时失败，退避后重试成功", trace_dir=args.trace_dir)
    log_step(args.run_id, 4, "aggregate", "简报已生成", shot="outputs/shots/demo.png", trace_dir=args.trace_dir)
    print(f"—— 回放 {args.run_id}（目录：{args.trace_dir}）——")
    replay(args.run_id, trace_dir=args.trace_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
