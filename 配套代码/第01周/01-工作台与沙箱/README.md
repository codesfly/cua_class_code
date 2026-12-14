# W1 · 工作台与任务拆解

> 对应 6 周课第 1 周（01–04 节），主线作业见 第 1 周综合作业（6 周教程归档 · 6 周选做归档）。W1–W3 共用同一个学员仓库，不要求真实账号、模型 API、SSH 或远程推送。本周必做汇总证据请按 4 小节模板（实际环境 / 失败与修复 / 自主修改 / AI 使用台账）写入 `evidence/week1.md`，并用 `grade.py --repo . --week 1` 本地自查；随堂记录可另存于 `evidence/w01.md`（选做归档）。

## 第一次准备

宿主机安装 Python 3.10+、Git、Docker Desktop（Linux 可用 Docker Engine 与 Compose 插件），启动 Docker。命令使用 macOS/Linux 的 Bash 或 zsh；Windows 使用启用 Docker 集成的 WSL2 Ubuntu 终端，尚需按验收记录核对 Windows 实测范围。先下载完整课程资料，终端进入有“配套代码”的目录。路径有空格时加引号。

```bash
python3 --version
git --version
docker --version
python3 配套代码/第01周/01-工作台与沙箱/init_project.py "$HOME/cua-camp"
cd "$HOME/cua-camp"
python3 lessons/W01/check_env.py --require-docker
```

预期初始化打印 `[ok] 已创建 …/cua-camp`，环境检查列出 Python、Git 和 Docker 版本。初始化脚本只复制课程白名单文件（省略目标路径参数时也默认创建在 `"$HOME/cua-camp"`），目标路径已存在时退出 1，保留现有内容；不要为了重跑删除旧仓库。之后每周先 `cd "$HOME/cua-camp"`，不再初始化。

学员仓库结构：

```text
cua-camp/
  task.md                    # 改写成自己的任务理解
  .gitignore
  lessons/W01/ W02/ W03/      # 本批课件副本，学员在副本中修改
  sandbox/docker-compose.yml
  outputs/                   # 课程模拟产物
  evidence/                  # 经检查后的文字证据
  private/lab/               # 桌面练习原始记录，不进 Git
```

## Python 环境与 AI 工具

```bash
python3 -m venv .venv
.venv/bin/python lessons/W01/check_env.py
.venv/bin/python lessons/W01/python_basics.py
```

虚拟环境隔离 Python 包，不隔离鼠标、文件权限或操作系统。W2、W3 的数据代码只有标准库依赖；零基础同学可以先跑一遍 `lessons/W01/python_basics.py` 熟悉变量、列表字典、条件循环、函数、类与对象、模块导入这 6 块积木（终端常用命令、`.venv`、Git 与 Docker 速查见 `lessons/W01/w1_cheatsheet.md`，Python 语法速查见 `lessons/W02/w2_cheatsheet.md`）。AI 工作台任选自己已能使用的编程助手；给它读 `task.md`，请它说明输入、输出、人工确认点。对照原文检查并把一条修正写进 `evidence/w01.md`。暂时无工具可用时先由自己标注这三项，工具接入另记，不把人工结果冒充模型输出。

## 第一次本地提交

```bash
git init -b main
git check-ignore .env .playwright/auth_state.json private/example.txt sandbox/sandbox-data/example.txt
```

预期打印四个路径，表示忽略规则覆盖了它们。这里只检查规则，不需要创建真实密钥。`.gitignore` 不会让已经被跟踪的文件自动消失，因此还要检查暂存区。

修改 `task.md` 最后一项：把“核对结果”具体写成检查哪些 ID、记录数或错误状态。先做一次忽略规则练习：

```bash
git check-ignore local-only/note.txt
```

预期没有输出、退出码 1；这是“尚未忽略”，不是 Git 坏了。在 `.gitignore` 末尾加一行 `local-only/` 后再运行，同一命令应打印路径。把前后差异记到 `evidence/w01.md`。

```bash
git add .gitignore task.md lessons sandbox/docker-compose.yml evidence/w01.md
git diff --cached --stat
git status --short
git commit -m "W1 建立 IP 助手学习工作台"
git log -1 --oneline
```

缺少作者信息时，先在当前仓库运行 `git config user.name "你的署名"` 和 `git config user.email "你的提交邮箱"`，再提交；不用 `--global` 修改别的项目。这里不需要 GitHub。已有远程仓库的人可以自行同步，SSH/GitHub 属于扩展练习。

## 隔离桌面预备配置（第 2 周正式启动，第 1 周选做）

> **进度说明**：6 周课第 1 周只需在宿主机 `.venv` 中完成 Python 语法、作品筛选、选题池防重与 `publish_check.py` 质检，**第 1 周必做不需要启动 Docker 容器**。`sandbox/docker-compose.yml` 已在初始化时拷入你的仓库，供第 2 周操作原生桌面坐标与无障碍控件树时直接使用（第 1 周网络空闲时也可按下面步骤提前拉取镜像选做体验）。

从学员仓库根目录执行：

```bash
docker compose -f sandbox/docker-compose.yml config
docker compose -f sandbox/docker-compose.yml up -d
docker compose -f sandbox/docker-compose.yml ps
```

> **国内网络加速、镜像摘要核对与离线预载（防卡顿指南）**：
> - `sandbox/docker-compose.yml` 默认使用上游滚动标签 `lscr.io/linuxserver/webtop:ubuntu-xfce`。拉取后可执行 `docker image inspect --format '{{index .RepoDigests 0}}' lscr.io/linuxserver/webtop:ubuntu-xfce` 记录当前镜像摘要，并在需要锁定环境时通过 `export CUA_WEBTOP_IMAGE=<镜像名@sha256:...>` 固定启动。
> - 若直连拉取较慢或超时，可用课程资料包提供的离线镜像包先载入本地：`docker load -i cua-webtop-ubuntu-xfce.tar`；或通过 `export CUA_WEBTOP_IMAGE=你的本地或国内加速镜像地址` 覆盖默认源，再运行 `up -d`。

浏览器打开 `https://localhost:3001`。仅在确认是自己刚启动的本机沙箱后处理自签证书提示。`up -d` 返回不等于桌面已就绪，看到桌面后打开**沙箱里的终端**。首次拉取镜像需网络；第 1 周暂未拉取不影响 `grade.py --week 1` 必做通过，第 2 周进入桌面实操前完成拉取即可。

若本机端口已占用，宿主终端先 `export CUA_LAB_PORT=13001`，再运行同一组 Compose 命令，浏览器改访问 13001。以后启动/停止该项目时保留这一变量。不要停止不认识的容器。

下面全部在**沙箱桌面的终端**执行（若容器内 `apt-get` 或 `pip` 下载缓慢，可先运行注释中的国内清华源切换命令，脚本已按架构区分 `amd64` 与 Apple Silicon `arm64`，并同时兼容旧 `.list` 与 Ubuntu 24.04 DEB822 `/etc/apt/sources.list.d/ubuntu.sources`）：

```bash
# 可选（仅当容器内下载慢时启用国内清华源，兼容 amd64/arm64 与 Ubuntu 24.04）：
# ARCH=$(dpkg --print-architecture)
# for f in /etc/apt/sources.list /etc/apt/sources.list.d/*.list /etc/apt/sources.list.d/ubuntu.sources; do
#   [ -f "$f" ] || continue
#   if [ "$ARCH" = "arm64" ]; then
#     sudo sed -i 's@https\?://ports\.ubuntu\.com/ubuntu-ports@https://mirrors.tuna.tsinghua.edu.cn/ubuntu-ports@g' "$f"
#   else
#     sudo sed -i 's@https\?://archive\.ubuntu\.com/ubuntu@https://mirrors.tuna.tsinghua.edu.cn/ubuntu@g; s@https\?://security\.ubuntu\.com/ubuntu@https://mirrors.tuna.tsinghua.edu.cn/ubuntu@g' "$f"
#   fi
# done
sudo apt-get update
sudo apt-get install -y python3-tk python3-venv scrot
test -f /config/.Xauthority || touch /config/.Xauthority
python3 -m venv /config/cua-venv
# 可选国内 PyPI 镜像：加 -i https://pypi.tuna.tsinghua.edu.cn/simple
/config/cua-venv/bin/python -m pip install pyautogui==0.9.54
/config/cua-venv/bin/python /lessons/W03/lab_input.py --mode manual --output /work/w01-manual.json
```

当前所用的课程镜像默认 X11 可用但未自动生成 `.Xauthority`，上面的 `test` 只在文件缺失时补空文件，供 Python Xlib 读取；不清空已有认证文件，也不执行 `xhost +`。

在新窗口里手动输入 `T-P001`，点 `Verify`。预期状态为 `verified`，终端 JSON 的 `expected` 和 `actual` 都是 `T-P001`。本周先确认隔离练习场可用；W3 再让代码输入。窗口 60 秒无结果会结束为 `timeout`，重跑换证据文件名。

宿主读取证据：

```bash
cat private/lab/w01-manual.json
docker compose -f sandbox/docker-compose.yml stop
```

把 JSON 中的结果和自己看到的现象摘录到 `evidence/w01.md`。宿主只共享课件只读目录和这一个练习输出目录；不要把容器当作能随意挂载个人文件的绝对安全边界。后续 `start` 可继续使用同一容器；若 `down` 后重建，系统安装包需重新检查，保存的 `/config` 目录仍在。

## 旧素材与来源

`hello_world.py`、`show_cursor.py`、`ssh-lab/` 留给旧录屏参考，本版必修按上面的独立窗口练习。旧视频的端口配置、全局 pip 安装和强制 SSH 作业以本文为准。

技术依据：[Webtop 官方文档](https://docs.linuxserver.io/images/docker-webtop/)、[Python venv](https://docs.python.org/3/library/venv.html)、[Git 忽略规则](https://git-scm.com/docs/gitignore)。Webtop 使用自签 HTTPS，虚拟环境只隔离包，Git 忽略规则不影响已经跟踪的文件。
