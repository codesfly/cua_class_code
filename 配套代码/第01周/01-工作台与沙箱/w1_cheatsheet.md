# W1 速查表 · 工作台、虚拟环境、Git 与隔离桌面

## 1. 终端与学员仓库初始化（宿主机）

```bash
python3 配套代码/第01周/01-工作台与沙箱/init_project.py "$HOME/cua-camp"
cd "$HOME/cua-camp"
python3 -m venv .venv
.venv/bin/python lessons/W01/check_env.py --require-docker
.venv/bin/python lessons/W01/python_basics.py
```

- 路径带空格或中文时始终加双引号（`"$HOME/cua-camp"`）；省略参数时默认创建在 `"$HOME/cua-camp"`。
- `init_project.py` 遇到已存在路径会退出 `1` 并拒绝覆盖；整门课沿用同一个仓库，不要重跑清空。
- 零基础先跑一遍 `lessons/W01/python_basics.py` 对照理解变量、列表/字典、条件/循环、函数、类与对象、模块导入 6 块积木（详细速查见 `lessons/W02/w2_cheatsheet.md`）。

## 2. Git 忽略规则与本地提交（宿主机）

```bash
git init -b main
git check-ignore -v .env .playwright/auth_state.json private/example.txt sandbox/sandbox-data/example.txt
git add .gitignore task.md lessons sandbox/docker-compose.yml evidence/w01.md
git --no-pager diff --cached --stat
git status --short
git commit -m "W1 建立 IP 助手学习工作台"
```

- `.gitignore` 只阻止**未跟踪**文件入库；已被 `git add` 过的文件需用 `git rm --cached <路径>` 移出暂存区。
- 绝不提交 `.env`、密钥、登录态、`private/`、`sandbox-data/`、`trace.zip`。

## 3. Docker 隔离桌面生命周期（宿主机）

| 命令 | 作用 | 数据与系统包变化 |
|---|---|---|
| `docker compose -f sandbox/docker-compose.yml config` | 校验 YAML 与变量展开 | 只读检查 |
| `docker compose -f sandbox/docker-compose.yml up -d` | 首次建容器并后台启动 | 启动后用浏览器开 `https://localhost:3001` |
| `docker compose -f sandbox/docker-compose.yml ps` | 查看容器运行状态与端口 | `Up` 不等于桌面已渲染完成 |
| `docker compose -f sandbox/docker-compose.yml stop` | 暂停容器（日常推荐） | 保留容器内已装 apt 包与 `/config` |
| `docker compose -f sandbox/docker-compose.yml start` | 唤醒已暂停容器 | 继续复用之前环境 |
| `docker compose -f sandbox/docker-compose.yml down` | 销毁容器 | 保留 `./sandbox-data`（`/config`），需重装系统 apt 包 |

- 端口冲突时：`export CUA_LAB_PORT=13001` 后再运行同一组 Compose 命令，后续管理保持同一变量。
- 只映射 `127.0.0.1`、只读 `/lessons:ro` 和独立输出 `/work`，不挂载整个个人主目录或 Docker socket。

## 4. 宿主与容器双环境边界

| 运行位置 | Python 路径 | 用途 |
|---|---|---|
| 宿主机学员仓库 | `.venv/bin/python` | `check_env.py`、`works.py`、`topics.py`、Playwright、Git、`grade.py` |
| 沙箱桌面终端 | `/config/cua-venv/bin/python` | `lab_input.py` 及后续容器内 PyAutoGUI 脚本 |
