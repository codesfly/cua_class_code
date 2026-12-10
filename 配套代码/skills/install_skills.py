#!/usr/bin/env python3
"""CUAIP 内容工作流 Skill 包跨端安装器、网页端指令导出器与独立 ZIP 打包脚本。

支持四类能力：
  1. `--init-profile <dir>`：生成个人账号配置文件 `account-profile.md` 与 `experience-pool.md`（已存在时不覆盖）；
2. 占位项检查：正式安装前扫描 `[待填写` 占位符，未填写本人语感样本与方向边界前先停下提醒（退出码 2），
   除非显式传入 `--demo-profile` 仅作课堂体验；
3. `--targets claude,codex,gemini,cursor,web`（或 `all`）与 `--tier core|video|all`：
   同时兼容本地四大 AI 编程工作台（Claude Code / Codex / Gemini CLI & Antigravity / Cursor `.mdc`）
   以及零命令行的纯网页端（ChatGPT Projects / Claude Projects / Gemini Gems / Grok Workspaces）；
4. `--build-zip <out.zip>`：将本技能包一键打成干净可分发的独立下载压缩包 `cuaip-skills-pack.zip`。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
import sys
import zipfile

SKILLS_ROOT = Path(__file__).resolve().parent

CORE_SKILLS: tuple[str, ...] = (
    "ip-topic-seed",
    "ip-script-craft",
    "ip-de-ai-lint",
    "ip-cover-pack",
    "ip-predict-retro",
)

VIDEO_SKILLS: tuple[str, ...] = (
    "video-storyboard-motion",
    "video-talking-head-fx",
    "video-voice-audio-master",
    "video-code-render",
)

SKILL_TOOL_BINDINGS: dict[str, tuple[str, ...]] = {
    "ip-predict-retro": ("prediction_lock.py",),
    "video-voice-audio-master": ("volc_tts_client.py", "audio_master_mix.py"),
    "video-code-render": ("stage_geometry_audit.py", "deterministic_render.py"),
}

VALID_TARGETS = ("claude", "codex", "gemini", "cursor", "web")
SKIP_NAMES = {"__pycache__", ".pytest_cache", ".DS_Store", ".mypy_cache", ".ruff_cache"}


def parse_frontmatter(md_text: str) -> tuple[dict[str, str], str]:
    """解析 SKILL.md 顶部的 YAML Frontmatter（name / description）与正文。"""
    text = md_text.replace("\r\n", "\n")
    if not text.startswith("---\n"):
        raise ValueError("缺少以 `---` 开头的 YAML Frontmatter")
    end_idx = text.find("\n---\n", 4)
    if end_idx == -1:
        raise ValueError("YAML Frontmatter 未闭合（缺少结束 `---`）")
    header_raw = text[4:end_idx]
    body = text[end_idx + 5 :].lstrip("\n")
    meta: dict[str, str] = {}
    for line in header_raw.splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        meta[k.strip()] = v.strip().strip('"').strip("'")
    if not meta.get("name") or not meta.get("description"):
        raise ValueError("Frontmatter 必须同时包含非空的 `name` 与 `description` 字段")
    return meta, body


def init_profile_dir(profile_dir: Path) -> int:
    account_dst = profile_dir / "account-profile.md"
    exp_dst = profile_dir / "experience-pool.md"
    if account_dst.exists() or exp_dst.exists():
        sys.stderr.write(
            f"[停] 个人配置已存在（{profile_dir}）；为保护你写好的语感样本拒绝覆盖。请直接用编辑器打开修改。\n"
        )
        return 1

    profile_dir.mkdir(parents=True, exist_ok=True)
    tpl_root = SKILLS_ROOT / "00-account-profile"
    shutil.copy2(tpl_root / "account-profile.template.md", account_dst)
    shutil.copy2(tpl_root / "experience-pool.template.md", exp_dst)
    shutil.copy2(tpl_root / "style-presets.md", profile_dir / "style-presets.md")
    print(f"[ok] 已创建个人账号配置目录：{profile_dir}")
    print(f"  1) 请先编辑 {account_dst}（替换所有 `[待填写` 占位项并贴入 3 段本人说话原话）")
    print(f"  2) 请按实拍或业务经历更新 {exp_dst}（暂无实拍可删掉示例行留空表头）")
    return 0


def resolve_and_validate_profile(
    profile_dir: Path | None,
    use_demo: bool,
) -> tuple[Path, Path]:
    """检查个人账号配置文件已替换占位符，返回 (account_profile_path, experience_pool_path)。"""
    if use_demo:
        ex_dir = SKILLS_ROOT / "00-account-profile" / "examples"
        return (
            ex_dir / "track-b-food-standards-profile.md",
            ex_dir / "track-b-experience-pool.md",
        )

    if profile_dir is None:
        raise ValueError("未指定 `--profile-dir`；请先用 `--init-profile` 创建并填写个人配置目录（或加 `--demo-profile` 体验）。")

    acc = profile_dir / "account-profile.md"
    exp = profile_dir / "experience-pool.md"
    if not acc.is_file():
        raise ValueError(f"找不到个人账号配置文件：{acc}（请先运行 `--init-profile {profile_dir}`）")
    if not exp.is_file():
        raise ValueError(f"找不到真实经历台账文件：{exp}（请先运行 `--init-profile {profile_dir}`）")

    acc_text = acc.read_text(encoding="utf-8-sig")
    unfilled = re.findall(r"\[待填写[^\]]*\]", acc_text)
    if unfilled:
        preview = "、".join(unfilled[:3])
        raise ValueError(
            f"检测到 {acc} 仍有 {len(unfilled)} 处未填写的模板占位项（如 {preview}）。\n"
            "为防止全班跑出雷同的机器腔文稿，请先填完个人赛道边界与本人说话样本后再执行安装。"
        )

    exp_text = exp.read_text(encoding="utf-8-sig")
    if "[待填写" in exp_text:
        raise ValueError(
            f"检测到 {exp} 仍保留 `[待填写` 示例占位行；请填入真实核对经历，或删掉示例占位行仅留表头。"
        )
    return acc, exp


def iter_selected_skill_dirs(tier: str) -> list[Path]:
    dirs: list[Path] = []
    if tier in ("core", "all"):
        dirs.extend(SKILLS_ROOT / "core" / name for name in CORE_SKILLS)
    if tier in ("video", "all"):
        dirs.extend(SKILLS_ROOT / "video" / name for name in VIDEO_SKILLS)
    for d in dirs:
        if not (d / "SKILL.md").is_file():
            raise FileNotFoundError(f"技能目录缺少 SKILL.md：{d}")
    return dirs


def _copy_skill_bundle(skill_src: Path, dest_dir: Path, acc_path: Path, exp_path: Path) -> None:
    if dest_dir.exists():
        shutil.rmtree(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)

    for item in sorted(skill_src.rglob("*")):
        if any(part in SKIP_NAMES for part in item.parts) or item.name.startswith("._"):
            continue
        if item.is_file():
            rel = item.relative_to(skill_src)
            target = dest_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)

    prof_dir = dest_dir / "profile"
    prof_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(acc_path, prof_dir / "account-profile.md")
    shutil.copy2(exp_path, prof_dir / "experience-pool.md")
    presets_src = SKILLS_ROOT / "00-account-profile" / "style-presets.md"
    if presets_src.is_file():
        shutil.copy2(presets_src, prof_dir / "style-presets.md")

    for tool_name in SKILL_TOOL_BINDINGS.get(skill_src.name, ()):
        tool_src = SKILLS_ROOT / "tools" / tool_name
        if tool_src.is_file():
            tools_dst = dest_dir / "tools"
            tools_dst.mkdir(parents=True, exist_ok=True)
            shutil.copy2(tool_src, tools_dst / tool_name)

    if skill_src.name == "video-code-render":
        tpl_src = SKILLS_ROOT / "templates"
        if tpl_src.is_dir():
            tpl_dst = dest_dir / "templates"
            tpl_dst.mkdir(parents=True, exist_ok=True)
            for tpl_item in sorted(tpl_src.glob("*")):
                if tpl_item.is_file() and not tpl_item.name.startswith("._"):
                    shutil.copy2(tpl_item, tpl_dst / tpl_item.name)


def _render_inlined_markdown(skill_src: Path) -> tuple[dict[str, str], str]:
    meta, body = parse_frontmatter((skill_src / "SKILL.md").read_text(encoding="utf-8-sig"))
    ref_dir = skill_src / "references"
    sections = [body.rstrip()]
    if ref_dir.is_dir():
        for ref_file in sorted(ref_dir.glob("*.md")):
            ref_text = ref_file.read_text(encoding="utf-8-sig").strip()
            sections.append(f"\n---\n\n<!-- 内联参考附录：{ref_file.name} -->\n\n{ref_text}")
    return meta, "\n".join(sections).strip() + "\n"


def export_cursor_rules(skill_dirs: list[Path], project_dir: Path, acc_path: Path, exp_path: Path) -> list[Path]:
    rules_dir = project_dir / ".cursor" / "rules"
    rules_dir.mkdir(parents=True, exist_ok=True)

    proj_prof = project_dir / "my-account-profile"
    proj_prof.mkdir(parents=True, exist_ok=True)
    if acc_path.resolve() != (proj_prof / "account-profile.md").resolve():
        shutil.copy2(acc_path, proj_prof / "account-profile.md")
    if exp_path.resolve() != (proj_prof / "experience-pool.md").resolve():
        shutil.copy2(exp_path, proj_prof / "experience-pool.md")
    presets_src = SKILLS_ROOT / "00-account-profile" / "style-presets.md"
    if presets_src.is_file():
        shutil.copy2(presets_src, proj_prof / "style-presets.md")

    written: list[Path] = []
    for sdir in skill_dirs:
        meta, combined_body = _render_inlined_markdown(sdir)
        mdc_path = rules_dir / f"{meta['name']}.mdc"
        mdc_content = (
            "---\n"
            f"description: {json.dumps(meta['description'], ensure_ascii=False)}\n"
            "globs:\n"
            "alwaysApply: false\n"
            "---\n\n"
            "> 个人账号配置位置：执行前请先读取当前工作区 `my-account-profile/account-profile.md` 与 `my-account-profile/experience-pool.md`。\n\n"
            f"{combined_body}"
        )
        mdc_path.write_text(mdc_content, encoding="utf-8")
        written.append(mdc_path)
    return written


def export_web_projects(skill_dirs: list[Path], web_out: Path, acc_path: Path, exp_path: Path) -> list[Path]:
    web_out.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    base_doc = web_out / "00-个人账号总规则（上传至Project知识库）.md"
    acc_text = acc_path.read_text(encoding="utf-8-sig").strip()
    exp_text = exp_path.read_text(encoding="utf-8-sig").strip()
    presets_src = SKILLS_ROOT / "00-account-profile" / "style-presets.md"
    presets_text = presets_src.read_text(encoding="utf-8-sig").strip() if presets_src.is_file() else ""
    base_doc.write_text(
        "# 个人账号配置与工作流说明（网页端 AI 知识库文件）\n\n"
        "> **网页端用法（适用于 ChatGPT Projects / Claude Projects / Gemini Gems / Grok Workspaces）**：\n"
        "> 1. 将本文件固定上传至网页端 Project 的「知识库 / Project Knowledge」；\n"
        "> 2. 需要执行哪一步（选题、顺写、去 AI 味、封面标题包、预测复盘、视频分镜与特效），就把同目录对应编号的 `.md` 指令粘贴或拖入会话；\n"
        "> 3. 涉及 `publish_check.py`、`prediction_lock.py`、`deterministic_render.py` 等本地确定性步骤时，存回本地仓库运行一行命令核验或渲染即可。\n\n"
        "---\n\n"
        f"{acc_text}\n\n---\n\n{exp_text}\n\n---\n\n{presets_text}\n",
        encoding="utf-8",
    )
    written.append(base_doc)

    for idx, sdir in enumerate(skill_dirs, 1):
        meta, combined_body = _render_inlined_markdown(sdir)
        out_file = web_out / f"{idx:02d}-{meta['name']}.md"
        out_file.write_text(
            f"# 网页端工作流指令 {idx:02d}｜{meta['name']}\n\n"
            f"> **适用时机**：{meta['description']}\n"
            "> **前置要求**：请结合 Project 知识库中的《00-个人账号总规则》执行，严禁虚构台账以外的个人亲历。\n\n"
            f"{combined_body}",
            encoding="utf-8",
        )
        written.append(out_file)
    return written


def build_standalone_zip(zip_path: Path) -> Path:
    zip_path = zip_path.expanduser().resolve()
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    files_written = 0
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(SKILLS_ROOT.rglob("*")):
            if not path.is_file() or path.is_symlink():
                continue
            if any(part in SKIP_NAMES for part in path.parts) or path.name.startswith("._"):
                continue
            if path.suffix in {".pyc", ".pyo"}:
                continue
            if path.resolve() == zip_path:
                continue
            rel = path.relative_to(SKILLS_ROOT).as_posix()
            zf.write(path, arcname=f"cuaip-skills-pack/{rel}")
            files_written += 1
    if files_written == 0:
        raise RuntimeError("打包结果为空，请检查 skills 目录结构")
    return zip_path


def _parse_targets(raw: str) -> list[str]:
    parts = [p.strip().lower() for p in raw.split(",") if p.strip()]
    if not parts:
        raise ValueError("`--targets` 不能为空")
    if "all" in parts:
        return list(VALID_TARGETS)
    unknown = [p for p in parts if p not in VALID_TARGETS]
    if unknown:
        raise ValueError(f"不支持的目标平台：{', '.join(unknown)}（可选：{', '.join(VALID_TARGETS)}, all）")
    deduped: list[str] = []
    for p in parts:
        if p not in deduped:
            deduped.append(p)
    return deduped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init-profile", type=Path, help="在指定目录初始化个人账号配置模板（已存在时不覆盖）")
    parser.add_argument("--build-zip", type=Path, help="打包独立的 cuaip-skills-pack.zip 下载包并退出")
    parser.add_argument("--profile-dir", type=Path, help="已填写完成的个人账号配置目录（含 account-profile.md）")
    parser.add_argument("--demo-profile", action="store_true", help="使用内置 Track B 示范配置快速体验安装")
    parser.add_argument(
        "--targets",
        default="claude,codex,gemini",
        help="安装目标，逗号分隔：claude,codex,gemini,cursor,web 或 all（默认 claude,codex,gemini）",
    )
    parser.add_argument(
        "--tier",
        choices=("core", "video", "all"),
        default="all",
        help="安装范围：core 仅装 5 个内容写作复盘 Skill；video 仅装 4 个视频导演渲染 Skill；all 安装全部 9 个（默认 all）",
    )
    parser.add_argument("--project-dir", type=Path, help="学员练习仓库目录（用于挂载 .agents/skills 与 Cursor .mdc）")
    parser.add_argument("--web-out", type=Path, help="网页端 Project 指令包导出目录（默认 <project-dir>/outputs/web-ai-skills）")
    parser.add_argument("--home-dir", type=Path, default=Path.home(), help="用户主目录路径（默认 $HOME，供测试隔离覆盖）")

    args = parser.parse_args(argv)

    if args.init_profile:
        return init_profile_dir(args.init_profile.expanduser().resolve())

    if args.build_zip:
        out_zip = build_standalone_zip(args.build_zip)
        print(json.dumps({"status": "zipped", "zip_path": str(out_zip)}, ensure_ascii=False))
        return 0

    try:
        targets = _parse_targets(args.targets)
        acc_path, exp_path = resolve_and_validate_profile(
            args.profile_dir.expanduser().resolve() if args.profile_dir else None,
            use_demo=args.demo_profile,
        )
        skill_dirs = iter_selected_skill_dirs(args.tier)
    except (ValueError, FileNotFoundError) as exc:
        sys.stderr.write(f"[停] {exc}\n")
        return 2

    home_dir = args.home_dir.expanduser().resolve()
    project_dir = args.project_dir.expanduser().resolve() if args.project_dir else Path.cwd().resolve()
    summary: dict[str, list[str]] = {}

    if "claude" in targets:
        root = home_dir / ".claude" / "skills"
        installed = []
        for sdir in skill_dirs:
            dst = root / sdir.name
            _copy_skill_bundle(sdir, dst, acc_path, exp_path)
            installed.append(str(dst))
        summary["claude"] = installed

    if "codex" in targets:
        root = home_dir / ".codex" / "skills"
        installed = []
        for sdir in skill_dirs:
            dst = root / sdir.name
            _copy_skill_bundle(sdir, dst, acc_path, exp_path)
            installed.append(str(dst))
        summary["codex"] = installed

    if "gemini" in targets:
        roots = [home_dir / ".gemini" / "config" / "skills"]
        if args.project_dir:
            roots.append(project_dir / ".agents" / "skills")
        installed = []
        for r in roots:
            for sdir in skill_dirs:
                dst = r / sdir.name
                _copy_skill_bundle(sdir, dst, acc_path, exp_path)
                installed.append(str(dst))
        summary["gemini"] = installed

    if "cursor" in targets:
        written = export_cursor_rules(skill_dirs, project_dir, acc_path, exp_path)
        summary["cursor"] = [str(p) for p in written]

    if "web" in targets:
        web_out = (
            args.web_out.expanduser().resolve()
            if args.web_out
            else (project_dir / "outputs" / "web-ai-skills")
        )
        written = export_web_projects(skill_dirs, web_out, acc_path, exp_path)
        summary["web"] = [str(p) for p in written]

    print(
        json.dumps(
            {
                "status": "installed",
                "tier": args.tier,
                "skills_count": len(skill_dirs),
                "demo_profile": bool(args.demo_profile),
                "targets": summary,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
