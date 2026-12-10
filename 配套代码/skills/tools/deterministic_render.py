#!/usr/bin/env python3
"""确定性时间轴寻帧（window.renderAt(t)）视频渲染与关键帧 QA 工具。

支持三种工作模式：
1. `--check-only`：毫秒级静态契约审计，检查 HTML 舞台是否声明了确定性寻帧入口（`renderAt` / `__timelines`），
   并拦截会导致逐帧抖动或离线静默失败的 `Date.now()`、`setInterval` 与外网 CDN 脚本引用；
2. `--qa-only`：根据 `timeline.json` 自动抽取每幕首帧、中点落定帧与跨幕转场峰值帧截图，3 秒完成肉眼质检；
3. 全量多协程并行寻帧渲染 + `ffmpeg` `BT.709` 色彩空间封装：将所有帧与唯一完整配乐母带 `audio_master_full.m4a`
   合成为高清 MP4 成片（默认不额外输出无配乐纯人声版 MP4）。
"""
from __future__ import annotations

import argparse
import asyncio
import functools
import http.server
import json
from pathlib import Path
import re
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading

NON_DETERMINISTIC_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("使用了挂钟时间 Date.now()（破坏逐帧确定性）", re.compile(r"\bDate\.now\s*\(")),
    ("使用了实时定时器 setInterval()（寻帧渲染下会失步）", re.compile(r"\bsetInterval\s*\(")),
    ("嵌入了 <iframe>（寻帧渲染无法同步驱动 iframe 内部画面，请改用分层本地截图）", re.compile(r"<iframe\b", re.IGNORECASE)),
    ("使用了笼统的 CSS transition: all（易引发非预期布局抖动）", re.compile(r"transition\s*:\s*all\b", re.IGNORECASE)),
    ("引用了外网 HTTP/HTTPS 脚本或样式（无网/云端容器会静默失效）", re.compile(r"""<(?:script|link)\b[^>]+(?:src|href)=["']https?://""", re.IGNORECASE)),
)


def check_determinism_contract(html_text: str, allow_external: bool = False) -> list[str]:
    """静态检查 HTML 视频舞台是否符合确定性时间轴寻帧契约。"""
    issues: list[str] = []
    if "renderAt" not in html_text and "__timelines" not in html_text:
        issues.append("舞台未定义 `window.renderAt(t)` 或 `__timelines` 确定性时间轴入口")
    for label, pat in NON_DETERMINISTIC_PATTERNS:
        if allow_external and "外网" in label:
            continue
        if pat.search(html_text):
            issues.append(label)
    return issues


def load_and_validate_timeline(timeline_path: Path) -> dict[str, object]:
    data = json.loads(timeline_path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("timeline.json 顶层必须为 JSON 对象")
    fps = int(data.get("fps", 30))
    duration = float(data.get("total_duration", 0.0))
    if fps <= 0 or fps > 120:
        raise ValueError(f"非法帧率 fps={fps}")
    if duration <= 0:
        raise ValueError(f"total_duration 必须大于 0（当前 {duration}）")
    data["fps"] = fps
    data["total_duration"] = duration
    return data


def compute_qa_timestamps(timeline: dict[str, object]) -> list[tuple[str, float]]:
    """为每一幕自动挑选入场后落定帧与接缝转场帧，用于 3 秒快速视觉质检。"""
    total = float(timeline["total_duration"])
    scenes = timeline.get("scenes")
    targets: list[tuple[str, float]] = [("t000_first_frame", 0.0)]
    if isinstance(scenes, list) and scenes:
        for idx, sc in enumerate(scenes):
            if not isinstance(sc, dict):
                continue
            s_start = max(0.0, float(sc.get("start", 0.0)))
            s_end = min(total, float(sc.get("end", total)))
            mid = round((s_start + s_end) / 2.0, 3)
            targets.append((f"scene{idx:02d}_mid", mid))
            if s_end < total:
                targets.append((f"scene{idx:02d}_seam", round(max(0.0, s_end - 0.033), 3)))
    else:
        step = max(0.5, total / 4.0)
        t = step
        k = 1
        while t < total:
            targets.append((f"sample{k:02d}", round(t, 3)))
            t += step
            k += 1
    targets.append(("t_end_signature", round(max(0.0, total - 0.1), 3)))
    return targets


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        pass


class _ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


def _start_local_server(serve_dir: Path) -> tuple[_ThreadedHTTPServer, int]:
    handler = functools.partial(_QuietHandler, directory=str(serve_dir))
    server = _ThreadedHTTPServer(("127.0.0.1", 0), handler)
    port = int(server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


async def _render_frames_async(
    url: str,
    width: int,
    height: int,
    scale: float,
    tasks: list[tuple[str, float]],
    out_dir: Path,
    workers: int,
) -> None:
    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        raise RuntimeError("未安装 playwright，请先执行 pip install playwright && playwright install chromium") from exc

    out_dir.mkdir(parents=True, exist_ok=True)
    shards: list[list[tuple[str, float]]] = [tasks[i::workers] for i in range(max(1, workers))]

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)

        async def _worker(chunk: list[tuple[str, float]]) -> None:
            if not chunk:
                return
            ctx = await browser.new_context(
                viewport={"width": width, "height": height},
                device_scale_factor=scale,
            )
            page = await ctx.new_page()
            await page.goto(url, wait_until="load")
            await page.evaluate(
                """(t0) => {
                    if (typeof window.renderAt === 'function') {
                        window.renderAt(t0);
                    }
                }""",
                chunk[0][1],
            )
            for fname, t_sec in chunk:
                await page.evaluate(
                    """(t) => {
                        if (typeof window.renderAt === 'function') {
                            window.renderAt(t);
                        } else if (window.__timelines) {
                            Object.values(window.__timelines).forEach((tl) => tl && tl.seek && tl.seek(t));
                        }
                    }""",
                    t_sec,
                )
                await page.screenshot(path=str(out_dir / fname), type="jpeg", quality=95)
            await ctx.close()

        await asyncio.gather(*(_worker(c) for c in shards))
        await browser.close()


def mux_frames_with_master_audio(
    ffmpeg_bin: str,
    frames_dir: Path,
    audio_master: Path,
    output_mp4: Path,
    fps: int,
) -> list[str]:
    cmd = [
        ffmpeg_bin,
        "-y",
        "-framerate",
        str(fps),
        "-start_number",
        "0",
        "-i",
        str(frames_dir / "frame_%05d.jpg"),
        "-i",
        str(audio_master),
        "-vf",
        "scale=in_range=full:out_range=tv,format=yuv420p",
        "-c:v",
        "libx264",
        "-profile:v",
        "high",
        "-crf",
        "17",
        "-preset",
        "medium",
        "-pix_fmt",
        "yuv420p",
        "-color_range",
        "tv",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-g",
        str(fps * 2),
        "-c:a",
        "aac",
        "-b:a",
        "320k",
        "-ar",
        "48000",
        "-movflags",
        "+faststart",
        "-shortest",
        str(output_mp4),
    ]
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg 封装 MP4 失败：{proc.stderr[-360:]}")
    return cmd


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", type=Path, required=True, help="动态视频舞台 HTML 路径")
    parser.add_argument("--timeline", type=Path, required=True, help="时间轴 JSON 路径")
    parser.add_argument("--check-only", action="store_true", help="仅做确定性契约与时间轴静态校验")
    parser.add_argument("--qa-only", action="store_true", help="仅抽取每幕与转场关键帧快照到 --out-dir")
    parser.add_argument("--out-dir", type=Path, help="QA 快照或序列帧输出目录")
    parser.add_argument("--audio", type=Path, help="唯一完整配乐母带路径（如 audio_master_full.m4a，全量渲染必填）")
    parser.add_argument("--output", type=Path, help="最终输出的完整配乐版 MP4 路径")
    parser.add_argument("--workers", type=int, default=4, help="并行渲染浏览器上下文数（默认 4）")
    parser.add_argument("--scale", type=float, default=1.0, help="渲染缩放倍率（1.0=1080p, 1.333=2K, 0.667=720p 预检）")
    parser.add_argument(
        "--style",
        default="",
        help="可选：覆盖舞台风格预设代号（如 editorial-paper / swiss-tech / obsidian-terminal / executive-navy / warm-linen / high-contrast-news）",
    )
    parser.add_argument("--allow-external", action="store_true", help="允许保留外网资源引用（默认拦截）")
    args = parser.parse_args(argv)

    if not args.html.is_file():
        sys.stderr.write(f"[停] 找不到舞台 HTML：{args.html}\n")
        return 1
    if not args.timeline.is_file():
        sys.stderr.write(f"[停] 找不到时间轴 JSON：{args.timeline}\n")
        return 1

    try:
        timeline = load_and_validate_timeline(args.timeline)
    except ValueError as exc:
        sys.stderr.write(f"[停] 时间轴校验未通过：{exc}\n")
        return 2

    issues = check_determinism_contract(
        args.html.read_text(encoding="utf-8-sig"),
        allow_external=args.allow_external,
    )
    if issues:
        sys.stderr.write("[停] 舞台确定性契约检查未通过：\n  - " + "\n  - ".join(issues) + "\n")
        return 2

    fps = int(timeline["fps"])
    total_dur = float(timeline["total_duration"])
    width = int(timeline.get("width", 1920))
    height = int(timeline.get("height", 1080))
    total_frames = max(1, int(round(total_dur * fps)))

    if args.check_only:
        print(
            json.dumps(
                {
                    "status": "contract_verified",
                    "stage": args.html.name,
                    "fps": fps,
                    "total_duration": total_dur,
                    "total_frames": total_frames,
                },
                ensure_ascii=False,
            )
        )
        return 0

    style_id = (args.style or str(timeline.get("style", ""))).strip()
    serve_root = args.html.resolve().parent
    server, port = _start_local_server(serve_root)
    url = f"http://127.0.0.1:{port}/{args.html.name}"
    if style_id:
        url += f"?style={style_id}"

    try:
        if args.qa_only:
            qa_dir = args.out_dir or (serve_root / "qa_shots")
            qa_targets = [(f"{name}.jpg", ts) for name, ts in compute_qa_timestamps(timeline)]
            asyncio.run(_render_frames_async(url, width, height, args.scale, qa_targets, qa_dir, workers=min(2, args.workers)))
            print(json.dumps({"status": "qa_rendered", "shots": len(qa_targets), "out_dir": str(qa_dir)}, ensure_ascii=False))
            return 0

        if not args.audio or not args.audio.is_file():
            sys.stderr.write("[停] 全量视频渲染必须提供已混音的唯一完整配乐母带 `--audio audio_master_full.m4a`。\n")
            return 2
        if not args.output:
            sys.stderr.write("[停] 全量视频渲染必须指定 `--output <成品-完整配乐版.mp4>`。\n")
            return 1
        ffmpeg_bin = shutil.which("ffmpeg")
        if not ffmpeg_bin:
            sys.stderr.write("[停] PATH 中未找到 ffmpeg，无法封装 MP4。\n")
            return 1

        with tempfile.TemporaryDirectory(prefix="cuaip-frames-") as tmp_frames:
            frames_dir = args.out_dir or Path(tmp_frames)
            frame_tasks = [(f"frame_{idx:05d}.jpg", idx / float(fps)) for idx in range(total_frames)]
            asyncio.run(
                _render_frames_async(url, width, height, args.scale, frame_tasks, frames_dir, workers=max(1, args.workers))
            )
            mux_frames_with_master_audio(ffmpeg_bin, frames_dir, args.audio, args.output, fps=fps)

        print(
            json.dumps(
                {
                    "status": "rendered",
                    "output_mp4": str(args.output),
                    "frames": total_frames,
                    "fps": fps,
                },
                ensure_ascii=False,
            )
        )
        return 0
    except RuntimeError as exc:
        sys.stderr.write(f"[停] {exc}\n")
        return 1
    finally:
        server.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
