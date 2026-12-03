"""新建第 1 周学员目录；拒绝覆盖已存在的路径。仅复制课程白名单文件。"""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil

# (源子目录名, 学员仓库 lessons/<dst_sub> 目录名, 白名单文件列表)
# 学员仓库内保留 lessons/W01..W03 兼容目录，确保与判分器及课内命令一致。
MODULES: list[tuple[str, str, list[str]]] = [
    ("01-工作台与沙箱", "W01", ["check_env.py", "task.example.md", "show_cursor.py", "python_basics.py", "w1_cheatsheet.md"]),
    ("02-作品数据筛选", "W02", ["works.py", "works.example.json", "works.second.json", "works.bad.json", "w2_cheatsheet.md"]),
    ("03-选题池与桌面输入", "W03", ["topics.py", "publish_check.py", "candidates.csv", "inbox.bad.csv", "inbox.conflict.csv", "lab_input.py", "requirements.txt", "w3_cheatsheet.md"]),
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "destination",
        nargs="?",
        type=Path,
        default=Path.home() / "cua-camp",
        help="目标学员仓库路径（默认 $HOME/cua-camp）",
    )
    args = parser.parse_args(argv)
    week1_root = Path(__file__).resolve().parent.parent
    w01_src = week1_root / "01-工作台与沙箱"
    target = args.destination.expanduser().absolute()
    created_target = False
    try:
        if target.exists() or target.is_symlink():
            raise ValueError("目标路径已存在；请沿用现有仓库或选择新路径，不覆盖初始化")
        copies: list[tuple[Path, Path]] = [
            (week1_root / src_dir / name, Path("lessons") / dst_sub / name)
            for src_dir, dst_sub, names in MODULES
            for name in names
        ]
        copies += [
            (w01_src / "gitignore.txt", Path(".gitignore")),
            (w01_src / "sandbox/docker-compose.yml", Path("sandbox/docker-compose.yml")),
            (w01_src / "task.example.md", Path("task.md")),
        ]
        for src, _ in copies:
            if not src.is_file():
                raise ValueError(f"课程包不完整：缺少 {src.name}")
        target.mkdir(parents=True, exist_ok=False)
        created_target = True
        for src, relative in copies:
            dest = target / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
        for folder in ["outputs", "evidence", "private/lab"]:
            (target / folder).mkdir(parents=True, exist_ok=True)
    except (OSError, ValueError) as error:
        if created_target and target.exists():
            shutil.rmtree(target, ignore_errors=True)
        parser.exit(1, f"[停] {error}\n")
    print(f"[ok] 已创建 {target}")
    print("下一步：进入该目录，检查环境并执行 git init；不会自动连接远程。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
