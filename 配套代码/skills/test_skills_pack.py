"""离线单元测试：验证 5+4 内容与代码化视频全链路工作流 Skill 包、跨端安装器与 5 个确定性工具。"""
from __future__ import annotations

import json
from pathlib import Path
import re
import struct
import zipfile

import pytest

from . import install_skills
from .tools import (
    audio_master_mix,
    deterministic_render,
    prediction_lock,
    stage_geometry_audit,
    volc_tts_client,
)

SKILLS_DIR = Path(__file__).resolve().parent


def test_all_nine_skills_have_valid_frontmatter_and_zero_hardcoded_home_paths() -> None:
    core_dirs = install_skills.iter_selected_skill_dirs("core")
    video_dirs = install_skills.iter_selected_skill_dirs("video")
    all_dirs = install_skills.iter_selected_skill_dirs("all")
    assert len(core_dirs) == 5
    assert len(video_dirs) == 4
    assert len(all_dirs) == 9

    forbidden_patterns = (r"/(?:Users|home)/[A-Za-z0-9._-]+/",)
    for text_file in SKILLS_DIR.rglob("*"):
        if not text_file.is_file() or text_file.name == "test_skills_pack.py":
            continue
        if text_file.suffix.lower() not in {".md", ".py", ".html", ".json"}:
            continue
        content = text_file.read_text(encoding="utf-8")
        for pat in forbidden_patterns:
            assert not re.search(pat, content), f"{text_file} 包含硬编码本机绝对路径：{pat}"

    for sdir in all_dirs:
        meta, body = install_skills.parse_frontmatter((sdir / "SKILL.md").read_text(encoding="utf-8"))
        assert meta["name"] == sdir.name
        assert len(meta["description"]) >= 20
        assert len(body) >= 240


def test_profile_init_blocks_unfilled_and_refuses_overwrite(tmp_path: Path) -> None:
    prof_dir = tmp_path / "my-profile"
    assert install_skills.main(["--init-profile", str(prof_dir)]) == 0
    assert install_skills.main(["--init-profile", str(prof_dir)]) == 1

    rc = install_skills.main(
        [
            "--profile-dir",
            str(prof_dir),
            "--home-dir",
            str(tmp_path / "home"),
            "--targets",
            "claude",
        ]
    )
    assert rc == 2


def test_install_all_nine_skills_across_cli_ide_and_web_targets(tmp_path: Path) -> None:
    fake_home = tmp_path / "home"
    proj_dir = tmp_path / "cua-camp"
    web_dir = tmp_path / "web-export"
    proj_dir.mkdir()

    rc = install_skills.main(
        [
            "--demo-profile",
            "--tier",
            "all",
            "--targets",
            "all",
            "--home-dir",
            str(fake_home),
            "--project-dir",
            str(proj_dir),
            "--web-out",
            str(web_dir),
        ]
    )
    assert rc == 0

    assert (fake_home / ".claude" / "skills" / "video-storyboard-motion" / "SKILL.md").is_file()
    assert (fake_home / ".claude" / "skills" / "video-voice-audio-master" / "tools" / "audio_master_mix.py").is_file()
    assert (fake_home / ".claude" / "skills" / "video-code-render" / "tools" / "deterministic_render.py").is_file()
    assert (fake_home / ".claude" / "skills" / "video-code-render" / "templates" / "minimal-video-stage.html").is_file()
    assert (fake_home / ".codex" / "skills" / "video-talking-head-fx" / "profile" / "account-profile.md").is_file()
    assert (fake_home / ".codex" / "skills" / "video-talking-head-fx" / "profile" / "style-presets.md").is_file()
    assert (fake_home / ".gemini" / "config" / "skills" / "ip-cover-pack" / "SKILL.md").is_file()
    assert (proj_dir / ".agents" / "skills" / "video-code-render" / "SKILL.md").is_file()

    mdc = proj_dir / ".cursor" / "rules" / "video-storyboard-motion.mdc"
    assert mdc.is_file()
    mdc_text = mdc.read_text(encoding="utf-8")
    assert "alwaysApply: false" in mdc_text
    assert "峰值切线横推" in mdc_text
    assert "冯·雷斯托夫隔离效应" in mdc_text

    # 1 份账号总规则 + 9 份（5+4）独立指令 = 10 份文件
    web_files = sorted(p.name for p in web_dir.glob("*.md"))
    assert len(web_files) == 10
    assert web_files[0].startswith("00-个人账号总规则")

    zip_out = tmp_path / "dist" / "cuaip-skills-pack.zip"
    assert install_skills.main(["--build-zip", str(zip_out)]) == 0
    with zipfile.ZipFile(zip_out, "r") as zf:
        names = zf.namelist()
        assert "cuaip-skills-pack/video/video-storyboard-motion/SKILL.md" in names
        assert "cuaip-skills-pack/video/video-storyboard-motion/references/vibe-video-aesthetics-and-psychology.md" in names
        assert "cuaip-skills-pack/tools/deterministic_render.py" in names
        assert "cuaip-skills-pack/templates/minimal-video-stage.html" in names
        assert not any("__pycache__" in n for n in names)


def test_prediction_lock_allows_retro_append_but_blocks_prediction_tamper(tmp_path: Path) -> None:
    pred_file = tmp_path / "EP01.md"
    pred_file.write_text(
        "# EP01 盲预测\n\n"
        "- **发布时间**：待发布\n\n"
        "## 预测\n\n"
        "- 1. EW：4 分\n"
        "- 2. 播放档：2000-10000\n"
        "- 3. 开头留人：2s 跳出 <= 32%\n"
        "- 4. 行为预期：收藏率 >= 1.8%\n"
        "- 5. 看好与反事实：刚需痛点 / 封面字偏小\n\n"
        "## 复盘\n\n"
        "（待填）\n",
        encoding="utf-8",
    )

    assert prediction_lock.main(["lock", "--file", str(pred_file)]) == 0
    assert prediction_lock.main(["lock", "--file", str(pred_file)]) == 2

    updated = pred_file.read_text(encoding="utf-8").replace("待发布", "2026-12-10T20:00:00+08:00")
    updated = updated.replace("（待填）", "- T+3 自然播放：6,420（命中达标盘）")
    pred_file.write_text(updated, encoding="utf-8")
    assert prediction_lock.main(["verify", "--file", str(pred_file)]) == 0

    tampered = pred_file.read_text(encoding="utf-8").replace("2000-10000", "5000-20000")
    pred_file.write_text(tampered, encoding="utf-8")
    assert prediction_lock.main(["verify", "--file", str(pred_file)]) == 2


def test_tts_and_audio_master_ducking_guardrails(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        volc_tts_client.validate_cloned_speaker("zh_female_shuangkuaisisi_moon_bigtts")
    assert volc_tts_client.validate_cloned_speaker("S_myvoice01") == "S_myvoice01"

    sr = 1000
    pcm = b"".join(struct.pack("<h", i % 100) for i in range(sr))
    words = [
        {"word": "配料表", "start": 0.0, "end": 0.2},
        {"word": "看前四行。", "start": 0.8, "end": 1.0},
    ]
    trimmed_pcm, trimmed_words = volc_tts_client.trim_long_gaps_pcm_and_words(
        pcm, words, max_gap_sec=0.2, sample_rate=sr
    )
    assert len(trimmed_pcm) == (sr - 400) * 2
    assert trimmed_words[1]["start"] == pytest.approx(0.4, abs=0.005)

    # 验证混音母带：不给 BGM 也不开 --auto-ambient-bgm 时必须拦截（只出完整配乐版，退出码 2）
    fake_vocal = tmp_path / "vocal.mp3"
    fake_vocal.write_bytes(b"ID3-stub")
    out_m4a = tmp_path / "audio_master_full.m4a"
    assert audio_master_mix.main(["--vocal", str(fake_vocal), "--out", str(out_m4a)]) == 2

    # 开启 --auto-ambient-bgm --dry-run 时成功构造含 loudnorm=-16 与 sidechaincompress 的滤镜链
    assert (
        audio_master_mix.main(
            ["--vocal", str(fake_vocal), "--auto-ambient-bgm", "--out", str(out_m4a), "--dry-run"]
        )
        == 0
    )
    cmd = audio_master_mix.build_ffmpeg_mix_command(
        "ffmpeg", fake_vocal, out_m4a, duration_sec=45.0, auto_ambient_bgm=True
    )
    joined = " ".join(cmd)
    assert "loudnorm=I=-16.0" in joined
    assert "sidechaincompress=" in joined


def test_deterministic_render_contract_and_qa_timestamps(tmp_path: Path) -> None:
    tpl_html = SKILLS_DIR / "templates" / "minimal-video-stage.html"
    tpl_tl = SKILLS_DIR / "templates" / "minimal-timeline.json"
    presets_doc = (SKILLS_DIR / "00-account-profile" / "style-presets.md").read_text(encoding="utf-8")
    stage_doc = tpl_html.read_text(encoding="utf-8")
    for preset_id in (
        "editorial-paper",
        "swiss-tech",
        "obsidian-terminal",
        "executive-navy",
        "warm-linen",
        "high-contrast-news",
    ):
        assert preset_id in presets_doc
        assert f'data-style="{preset_id}"' in stage_doc

    assert stage_geometry_audit.main(["--html", str(tpl_html)]) == 0
    assert deterministic_render.main(["--html", str(tpl_html), "--timeline", str(tpl_tl), "--check-only"]) == 0

    tl_data = deterministic_render.load_and_validate_timeline(tpl_tl)
    qa_pts = deterministic_render.compute_qa_timestamps(tl_data)
    names = [n for n, _ in qa_pts]
    assert "t000_first_frame" in names
    assert "scene00_seam" in names
    assert "t_end_signature" in names

    # 含有 Date.now() / setInterval / iframe / transition:all / 外网 CDN 的非确定性页面必须被拦截（退出码 2）
    bad_stage = tmp_path / "bad_stage.html"
    bad_stage.write_text(
        "<!doctype html><html><head><script src='https://cdn.example.com/gsap.js'></script>"
        "<style>.box{transition: all 0.3s;}</style></head>"
        "<body><iframe src='about:blank'></iframe>"
        "<script>window.renderAt=(t)=>{console.log(Date.now()); setInterval(()=>{},100);}</script></body></html>",
        encoding="utf-8",
    )
    issues = deterministic_render.check_determinism_contract(bad_stage.read_text(encoding="utf-8"))
    assert len(issues) == 5
    bad_tl = tmp_path / "tl.json"
    bad_tl.write_text(json.dumps({"fps": 30, "total_duration": 5.0}), encoding="utf-8")
    assert deterministic_render.main(["--html", str(bad_stage), "--timeline", str(bad_tl), "--check-only"]) == 2
