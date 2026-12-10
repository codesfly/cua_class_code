#!/usr/bin/env python3
"""人声滤波压缩、背景音乐自动压低（Sidechain Ducking）与完整配乐音轨混音工具。

基本约定：
1. 全程只导出唯一一份带配乐（及可选转场音效）的完整音轨（如 `audio_master_full.m4a`），
   不额外生成纯人声无配乐文件，省去双倍渲染时间，避免上传发布时误选半成品。
2. 纯标准库 + 本机 `ffmpeg` 滤镜图实现，无需额外安装重量级音频科学计算包：
   - 人声链：80Hz 高通去桌面低频嗡声 -> 210Hz 暖度与 3.2kHz 咬字提亮 -> 6.6kHz 柔化齿音
     -> 动态压缩 -> EBU R128 `-16.0 LUFS` 响度标准化；
   - 配乐链：支持传入本地 BGM（自动循环对齐人声时长 + 首尾淡入淡出），或 `--auto-ambient-bgm`
     零素材自动合成温暖低频环境铺底；通过 `sidechaincompress` 实现人声开口时配乐自动平滑压低闪避。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

VOCAL_FILTER_CHAIN = (
    "highpass=f=80,"
    "equalizer=f=210:t=q:w=1.2:g=1.4,"
    "equalizer=f=3200:t=q:w=1.4:g=2.0,"
    "equalizer=f=6600:t=q:w=2.0:g=-1.2,"
    "acompressor=threshold=-20dB:ratio=2.4:attack=10:release=150:makeup=2,"
    "loudnorm=I=-16.0:TP=-1.5:LRA=8.0,"
    "aresample=48000,"
    "aformat=sample_fmts=fltp:channel_layouts=stereo"
)


def probe_duration_sec(media_path: Path, ffprobe_bin: str) -> float:
    proc = subprocess.run(
        [
            ffprobe_bin,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        raise RuntimeError(f"无法读取音频时长（{media_path}）：{proc.stderr.strip()[:200]}")
    return max(0.5, float(proc.stdout.strip()))


def build_ffmpeg_mix_command(
    ffmpeg_bin: str,
    vocal_path: Path,
    out_path: Path,
    duration_sec: float,
    bgm_path: Path | None = None,
    auto_ambient_bgm: bool = False,
    bgm_gain_db: float = -18.5,
    tail_pad_sec: float = 0.35,
) -> list[str]:
    """构造带人声美化与 Sidechain Ducking 闪避的确定性 ffmpeg 命令（纯函数，便于单测审计）。"""
    if bgm_path is None and not auto_ambient_bgm:
        raise ValueError("必须提供 `--bgm <配乐文件>` 或显式开启 `--auto-ambient-bgm`（只出完整配乐版）。")

    total_dur = round(duration_sec + max(0.0, tail_pad_sec), 3)
    fade_out_start = round(max(0.1, total_dur - 0.65), 3)

    cmd: list[str] = [ffmpeg_bin, "-y", "-i", str(vocal_path)]
    if bgm_path is not None:
        cmd.extend(["-stream_loop", "-1", "-i", str(bgm_path)])
        bgm_src_filter = (
            f"[1:a]atrim=0:{total_dur},asetpts=PTS-STARTPTS,"
            f"aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
            f"lowpass=f=4200,volume={bgm_gain_db}dB,"
            f"afade=t=in:st=0:d=0.45,afade=t=out:st={fade_out_start}:d=0.65[bgm_pre]"
        )
    else:
        # 零外部素材时，用温暖大七和弦正弦泛音生成干净低干扰环境底乐
        expr = (
            "0.35*sin(2*PI*130.81*t)+0.25*sin(2*PI*164.81*t)"
            "+0.22*sin(2*PI*196.00*t)+0.18*sin(2*PI*246.94*t)"
        )
        cmd.extend(["-f", "lavfi", "-i", f"aevalsrc='{expr}|{expr}':s=48000:d={total_dur}"])
        bgm_src_filter = (
            f"[1:a]lowpass=f=900,volume={bgm_gain_db - 3.0}dB,"
            f"afade=t=in:st=0:d=0.50,afade=t=out:st={fade_out_start}:d=0.65[bgm_pre]"
        )

    filter_complex = ";".join(
        [
            f"[0:a]{VOCAL_FILTER_CHAIN},apad=pad_dur={tail_pad_sec},atrim=0:{total_dur},asplit=2[voc_main][voc_sc]",
            bgm_src_filter,
            "[bgm_pre][voc_sc]sidechaincompress=threshold=0.025:ratio=4.5:attack=15:release=320[bgm_duck]",
            "[voc_main][bgm_duck]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
            "alimiter=limit=0.93[master_out]",
        ]
    )

    cmd.extend(["-filter_complex", filter_complex, "-map", "[master_out]"])
    if out_path.suffix.lower() == ".wav":
        cmd.extend(["-c:a", "pcm_s24le", "-ar", "48000", str(out_path)])
    else:
        cmd.extend(["-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-movflags", "+faststart", str(out_path)])
    return cmd


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vocal", type=Path, required=True, help="输入人声干声路径（.mp3 / .wav / .m4a）")
    parser.add_argument("--bgm", type=Path, help="背景纯音乐路径（未提供时需开启 --auto-ambient-bgm）")
    parser.add_argument("--auto-ambient-bgm", action="store_true", help="无现成配乐时自动生成极简温暖和弦底乐")
    parser.add_argument("--bgm-gain-db", type=float, default=-18.5, help="背景乐基准衰减分贝（默认 -18.5 dB）")
    parser.add_argument("--out", type=Path, required=True, help="输出唯一完整配乐母带路径（推荐 audio_master_full.m4a）")
    parser.add_argument("--dry-run", action="store_true", help="仅校验参数并打印混音滤镜计划，不实际执行转码")
    args = parser.parse_args(argv)

    if not args.vocal.is_file():
        sys.stderr.write(f"[停] 找不到人声干声文件：{args.vocal}\n")
        return 1
    if args.bgm is not None and not args.bgm.is_file():
        sys.stderr.write(f"[停] 找不到背景音乐文件：{args.bgm}\n")
        return 1
    if args.bgm is None and not args.auto_ambient_bgm:
        sys.stderr.write("[停] 全程只输出完整配乐版：请通过 --bgm 指定背景乐，或加 --auto-ambient-bgm 自动铺底。\n")
        return 2

    ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
    ffprobe_bin = shutil.which("ffprobe") or "ffprobe"

    if args.dry_run:
        cmd = build_ffmpeg_mix_command(
            ffmpeg_bin=ffmpeg_bin,
            vocal_path=args.vocal,
            out_path=args.out,
            duration_sec=60.0,
            bgm_path=args.bgm,
            auto_ambient_bgm=args.auto_ambient_bgm,
            bgm_gain_db=args.bgm_gain_db,
        )
        print(json.dumps({"status": "dry_run_ok", "out": str(args.out), "command": cmd}, ensure_ascii=False, indent=2))
        return 0

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        sys.stderr.write("[停] PATH 中未找到 ffmpeg / ffprobe，请先安装 ffmpeg。\n")
        return 1

    try:
        dur = probe_duration_sec(args.vocal, ffprobe_bin)
        cmd = build_ffmpeg_mix_command(
            ffmpeg_bin=ffmpeg_bin,
            vocal_path=args.vocal,
            out_path=args.out,
            duration_sec=dur,
            bgm_path=args.bgm,
            auto_ambient_bgm=args.auto_ambient_bgm,
            bgm_gain_db=args.bgm_gain_db,
        )
    except (ValueError, RuntimeError) as exc:
        sys.stderr.write(f"[停] {exc}\n")
        return 2

    args.out.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
    if proc.returncode != 0:
        sys.stderr.write(f"[停] 母带混音失败：{proc.stderr[-360:]}\n")
        return 1

    print(
        json.dumps(
            {
                "status": "ok",
                "master_audio": str(args.out),
                "vocal_duration_sec": round(dur, 2),
                "bgm_mode": "file" if args.bgm else "auto_ambient",
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
