#!/usr/bin/env python3
"""本人授权复刻音色配音与零漂移时间戳客户端（配套 ip-voice-tts 选装技能）。

核心工程约束：
1. `say` 正式合成硬性校验音色 ID 必须以 `S_` 开头（个人授权复刻音色），拒绝公共机器音色，防止全网撞声。
2. 凭据默认存储在仓库外 `~/.config/cuaip-tts/config.json`（权限 0600）或环境变量，不落地项目目录。
3. 采用单声道 24kHz 16-bit PCM 原生采样字节拼接计算时长，并支持 `--max-gap`（默认 0.22s）压缩标点长停顿，
   在裁剪静音采样点的同时精确前移后续全部字级时间戳，彻底消除多段 MP3 编码补白造成的字幕累积漂移。
"""
from __future__ import annotations

import argparse
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

SAMPLE_RATE = 24000
BYTES_PER_SAMPLE = 2  # 16-bit mono PCM
DEFAULT_CONFIG_PATH = Path.home() / ".config" / "cuaip-tts" / "config.json"
VOLC_V3_ENDPOINT = "https://openspeech.bytedance.com/api/v3/tts/unidirectional"


def validate_cloned_speaker(speaker_id: str) -> str:
    """正式出片仅放行 `S_` 开头的本人授权复刻音色。"""
    clean = speaker_id.strip()
    if not clean or not clean.startswith("S_"):
        raise ValueError(
            f"正式配音仅允许使用本人授权复刻音色（以 `S_` 开头），当前传入 `{clean or '<空>'}` 已拦截。"
        )
    return clean


def load_config(config_path: Path = DEFAULT_CONFIG_PATH) -> dict[str, str]:
    cfg: dict[str, str] = {}
    if config_path.is_file():
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            cfg.update({str(k): str(v) for k, v in raw.items() if v is not None})
    if os.environ.get("VOLC_TTS_API_KEY"):
        cfg["api_key"] = os.environ["VOLC_TTS_API_KEY"].strip()
    if os.environ.get("VOLC_TTS_SPEAKER"):
        cfg["speaker"] = os.environ["VOLC_TTS_SPEAKER"].strip()
    if os.environ.get("VOLC_TTS_RESOURCE_ID"):
        cfg["resource_id"] = os.environ["VOLC_TTS_RESOURCE_ID"].strip()
    cfg.setdefault("resource_id", "seed-icl-2.0")
    return cfg


def save_config(api_key: str, speaker: str, resource_id: str, config_path: Path = DEFAULT_CONFIG_PATH) -> Path:
    validate_cloned_speaker(speaker)
    config_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "api_key": api_key.strip(),
        "speaker": speaker.strip(),
        "resource_id": resource_id.strip() or "seed-icl-2.0",
    }
    config_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.chmod(config_path, 0o600)
    return config_path


def trim_long_gaps_pcm_and_words(
    pcm_bytes: bytes,
    words: list[dict[str, object]],
    max_gap_sec: float = 0.22,
    sample_rate: int = SAMPLE_RATE,
) -> tuple[bytes, list[dict[str, object]]]:
    """将相邻字词之间超过 `max_gap_sec` 的静音间隔裁剪到 `max_gap_sec`，并同步前移后续字级时间戳。"""
    if max_gap_sec <= 0 or not words or not pcm_bytes:
        return pcm_bytes, [dict(w) for w in words]

    total_samples = len(pcm_bytes) // BYTES_PER_SAMPLE
    out_chunks: list[bytes] = []
    adjusted: list[dict[str, object]] = []
    cursor_sample = 0
    shifted_sec = 0.0

    for idx, item in enumerate(words):
        start_s = max(0.0, float(item["start"]))
        end_s = max(start_s, float(item["end"]))
        prev_end_s = float(words[idx - 1]["end"]) if idx > 0 else 0.0
        gap = start_s - prev_end_s

        if gap > max_gap_sec:
            keep_end_sample = min(total_samples, int(round((prev_end_s + max_gap_sec) * sample_rate)))
            resume_sample = min(total_samples, int(round(start_s * sample_rate)))
            if keep_end_sample > cursor_sample:
                out_chunks.append(pcm_bytes[cursor_sample * BYTES_PER_SAMPLE : keep_end_sample * BYTES_PER_SAMPLE])
            cut_samples = max(0, resume_sample - keep_end_sample)
            shifted_sec += cut_samples / float(sample_rate)
            cursor_sample = resume_sample

        new_item = dict(item)
        new_item["start"] = round(max(0.0, start_s - shifted_sec), 3)
        new_item["end"] = round(max(float(new_item["start"]), end_s - shifted_sec), 3)
        adjusted.append(new_item)

    if cursor_sample < total_samples:
        out_chunks.append(pcm_bytes[cursor_sample * BYTES_PER_SAMPLE :])

    return b"".join(out_chunks), adjusted


def words_to_srt(words: list[dict[str, object]], max_cue_chars: int = 18) -> str:
    """将字级时间戳聚合成自然单行 SRT 字幕（无闪烁整句展示）。"""
    if not words:
        return ""
    breaks = {"。", "！", "？", "；", "，", "、", ".", "!", "?", ";", ","}
    cues: list[tuple[float, float, str]] = []
    buf_text = ""
    buf_start: float | None = None
    buf_end = 0.0

    for w in words:
        token = str(w.get("word", ""))
        if not token.strip():
            continue
        ws = float(w["start"])
        we = float(w["end"])
        if buf_start is None:
            buf_start = ws
        buf_text += token
        buf_end = we
        if any( token.endswith(b) for b in breaks ) or len(buf_text) >= max_cue_chars:
            clean_line = buf_text.strip("，。！？；、,.!?; ")
            if clean_line:
                cues.append((buf_start, buf_end, clean_line))
            buf_text = ""
            buf_start = None

    if buf_text.strip() and buf_start is not None:
        clean_line = buf_text.strip("，。！？；、,.!?; ")
        if clean_line:
            cues.append((buf_start, buf_end, clean_line))

    def _fmt_ts(sec: float) -> str:
        ms_total = max(0, int(round(sec * 1000)))
        hh, rem = divmod(ms_total, 3600_000)
        mm, rem = divmod(rem, 60_000)
        ss, ms = divmod(rem, 1000)
        return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"

    blocks = [
        f"{idx}\n{_fmt_ts(s)} --> {_fmt_ts(max(e, s + 0.25))}\n{txt}"
        for idx, (s, e, txt) in enumerate(cues, 1)
    ]
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def _synthesize_v3_pcm(text: str, api_key: str, speaker: str, resource_id: str) -> tuple[bytes, list[dict[str, object]]]:
    req_body = {
        "user": {"uid": "cuaip-tts"},
        "req_params": {
            "text": text,
            "speaker": speaker,
            "audio_params": {
                "format": "pcm",
                "sample_rate": SAMPLE_RATE,
                "enable_timestamp": True,
                "enable_subtitle": True,
            },
        },
    }
    req = urllib.request.Request(
        VOLC_V3_ENDPOINT,
        data=json.dumps(req_body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "X-Api-Key": api_key,
            "X-Api-Resource-Id": resource_id,
        },
        method="POST",
    )
    pcm_parts: list[bytes] = []
    words: list[dict[str, object]] = []
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            for raw_line in resp:
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                pkt = json.loads(line)
                code = int(pkt.get("code", 0))
                if code not in (0, 20000000):
                    raise RuntimeError(f"语音接口返回错误码 {code}: {pkt.get('message')}")
                audio_b64 = pkt.get("data")
                if audio_b64:
                    pcm_parts.append(base64.b64decode(audio_b64))
                for sub in pkt.get("sentence", {}).get("words", []) or []:
                    words.append(
                        {
                            "word": str(sub.get("word", "")),
                            "start": float(sub.get("startTime", 0.0)) / 1000.0,
                            "end": float(sub.get("endTime", 0.0)) / 1000.0,
                        }
                    )
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:240]
        raise RuntimeError(f"HTTP {exc.code} 调用失败（请检查 API Key 是否复制成了名称而非 UUID）：{detail}") from exc

    return b"".join(pcm_parts), words


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_cfg = sub.add_parser("config", help="保存或查看本机复刻音色配置（存储在仓库外 ~/.config/cuaip-tts/）")
    p_cfg.add_argument("--api-key", help="火山引擎豆包语音 API Key（UUID 值）")
    p_cfg.add_argument("--speaker", help="本人授权复刻音色 ID（必须以 S_ 开头）")
    p_cfg.add_argument("--resource-id", default="seed-icl-2.0", help="资源代次 ID（默认 seed-icl-2.0）")
    p_cfg.add_argument("--config-path", type=Path, default=DEFAULT_CONFIG_PATH)

    p_doc = sub.add_parser("doctor", help="检查本机凭据格式、复刻音色前缀与 ffmpeg 环境")
    p_doc.add_argument("--config-path", type=Path, default=DEFAULT_CONFIG_PATH)

    p_say = sub.add_parser("say", help="将 TTS 中文读法文稿合成为 mp3 + 字级时间戳 JSON + SRT")
    p_say.add_argument("text_file", type=Path, help="已转换符号读法的 script.tts.txt 路径")
    p_say.add_argument("--out-prefix", type=Path, required=True, help="输出文件前缀（如 outputs/audio/ep01）")
    p_say.add_argument("--speaker", help="可选：覆盖默认本人复刻音色 ID（必须 S_ 开头）")
    p_say.add_argument("--max-gap", type=float, default=0.22, help="相邻词最长保留停顿秒数（默认 0.22，传 0 关闭）")
    p_say.add_argument("--config-path", type=Path, default=DEFAULT_CONFIG_PATH)

    args = parser.parse_args(argv)

    if args.cmd == "config":
        if args.api_key or args.speaker:
            if not (args.api_key and args.speaker):
                sys.stderr.write("[停] 写入配置时需同时提供 --api-key 与 --speaker（S_ 开头）。\n")
                return 1
            try:
                saved = save_config(args.api_key, args.speaker, args.resource_id, args.config_path)
            except ValueError as exc:
                sys.stderr.write(f"[停] {exc}\n")
                return 2
            print(json.dumps({"status": "saved", "config_path": str(saved), "speaker": args.speaker}, ensure_ascii=False))
            return 0
        cfg = load_config(args.config_path)
        key_len = len(cfg.get("api_key", ""))
        print(
            json.dumps(
                {
                    "config_path": str(args.config_path),
                    "api_key_configured": key_len > 0,
                    "api_key_length": key_len,
                    "speaker": cfg.get("speaker", ""),
                    "resource_id": cfg.get("resource_id", ""),
                },
                ensure_ascii=False,
            )
        )
        return 0

    if args.cmd == "doctor":
        cfg = load_config(args.config_path)
        ffmpeg_bin = shutil.which("ffmpeg")
        issues: list[str] = []
        if not cfg.get("api_key"):
            issues.append("未配置 api_key")
        elif cfg["api_key"].startswith("api-key-"):
            issues.append("api_key 疑似误填了控制台密钥名称（api-key-...），请展开眼睛图标复制真实 UUID 值")
        try:
            validate_cloned_speaker(cfg.get("speaker", ""))
        except ValueError as exc:
            issues.append(str(exc))
        if not ffmpeg_bin:
            issues.append("PATH 中未找到 ffmpeg，请先安装 ffmpeg")
        report = {"status": "ok" if not issues else "blocked", "ffmpeg": ffmpeg_bin or "", "issues": issues}
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if not issues else 2

    # say
    if not args.text_file.is_file():
        sys.stderr.write(f"[停] 找不到输入文稿：{args.text_file}\n")
        return 1
    cfg = load_config(args.config_path)
    speaker = args.speaker or cfg.get("speaker", "")
    try:
        speaker = validate_cloned_speaker(speaker)
    except ValueError as exc:
        sys.stderr.write(f"[停] {exc}\n")
        return 2
    api_key = cfg.get("api_key", "")
    if not api_key:
        sys.stderr.write("[停] 未找到 API Key，请先运行 config 子命令或设置 VOLC_TTS_API_KEY。\n")
        return 2
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        sys.stderr.write("[停] 未找到 ffmpeg，无法编码输出音频。\n")
        return 1

    text = args.text_file.read_text(encoding="utf-8-sig").strip()
    if not text:
        sys.stderr.write("[停] 输入文稿为空。\n")
        return 1

    try:
        pcm_raw, words_raw = _synthesize_v3_pcm(text, api_key, speaker, cfg.get("resource_id", "seed-icl-2.0"))
    except RuntimeError as exc:
        sys.stderr.write(f"[停] {exc}\n")
        return 1

    pcm_final, words_final = trim_long_gaps_pcm_and_words(pcm_raw, words_raw, max_gap_sec=args.max_gap)
    out_prefix: Path = args.out_prefix
    out_prefix.parent.mkdir(parents=True, exist_ok=True)
    mp3_path = out_prefix.with_suffix(".mp3")
    words_path = out_prefix.with_suffix(".words.json")
    srt_path = out_prefix.with_suffix(".srt")

    proc = subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-f",
            "s16le",
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            "1",
            "-i",
            "pipe:0",
            "-codec:a",
            "libmp3lame",
            "-qscale:a",
            "2",
            str(mp3_path),
        ],
        input=pcm_final,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0:
        sys.stderr.write(f"[停] ffmpeg 转码失败：{proc.stderr.decode('utf-8', errors='replace')[:240]}\n")
        return 1

    words_path.write_text(json.dumps(words_final, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    srt_path.write_text(words_to_srt(words_final), encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "ok",
                "speaker": speaker,
                "mp3": str(mp3_path),
                "words_json": str(words_path),
                "srt": str(srt_path),
                "duration_sec": round(len(pcm_final) / float(SAMPLE_RATE * BYTES_PER_SAMPLE), 2),
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
