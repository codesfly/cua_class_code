"""只读检查基础命令，不读取凭据，不启动 Docker。"""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys

COMMAND_TIMEOUT_SECONDS = 10


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-docker", action="store_true")
    args = parser.parse_args(argv)
    failed = sys.version_info < (3, 10)
    print(f"Python {sys.version.split()[0]}：{'不符合 >=3.10' if failed else '通过'}")
    for command, required in [("git", True), ("docker", args.require_docker)]:
        found = shutil.which(command)
        if found:
            try:
                result = subprocess.run(
                    [found, "--version"],
                    capture_output=True,
                    text=True,
                    timeout=COMMAND_TIMEOUT_SECONDS,
                )
            except subprocess.TimeoutExpired:
                print(f"{command}：版本检查超时（>{COMMAND_TIMEOUT_SECONDS}s）")
                failed |= required
                continue
            print(result.stdout.strip() or result.stderr.strip())
            failed |= required and result.returncode != 0
        else:
            print(f"{command}：未找到（{'必需' if required else '沙箱环节需要'}）")
            failed |= required
    print(f"当前目录：{Path.cwd()}")
    print("Docker 客户端存在不代表引擎已启动；沙箱步骤再运行 docker compose ps。")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
