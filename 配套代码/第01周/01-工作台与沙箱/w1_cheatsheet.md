# W1 速查表 · 终端常用命令、工作台、虚拟环境、Git 与隔离桌面

## 1. 终端高频命令、路径符号与急救快捷键（宿主机）

| 类别 | 命令 / 符号 | 作用与安全提醒 |
|---|---|---|
| **看位置 / 切目录** | `pwd` / `cd 路径` / `cd ..` / `cd "$HOME"` | 打印当前完整路径；切入指定目录 / 退回上一级 / 回到个人主目录 |
| **列文件与隐藏项** | `ls` / `ls -la` | `ls` 只列普通文件；加 `-la` 看详情与点号 `.` 开头的隐藏文件（如 `.gitignore`、`.venv`、`.git`、`.env`） |
| **4 个路径符号** | `/`、`相对路径`、`.`、`..` | `/` 开头为绝对路径；不以 `/` 开头从当前目录出发；`.` 表示当前目录，`..` 表示上一级；含空格或中文一律加英文双引号 |
| **建目录 / 建空文件** | `mkdir 名称` / `mkdir -p a/b` / `touch 文件` | 新建目录（`-p` 可连建父目录）；`touch` 新建空文件 |
| **看文件内容** | `cat 文件` / `head -n 5 文件` / `tail -n 5 文件` | 不开编辑器直接打印全文、前 5 行或末尾 5 行 |
| **复制与改名移动** | `cp 源 目标`（`cp -r` 拷目录）/ `mv 源 目标` | 修改前先 `cp` 留备份；`mv` 负责移动或重命名 |
| **删除（高危红线）** | `rmdir 空目录` / `rm 文件` | `rmdir` 仅删空目录最安全；**命令行 `rm` 不进回收站，严禁盲敲 `rm -rf` 乱删目录** |
| **变量 / 重定向 / 退出码** | `export K="V"` / `>` / `>>` / `echo $?` / `#` | `export` 仅当前终端窗口生效；`>` 覆盖写入（慎用），`>>` 末尾追加一行；`echo $?` 看上条命令退出码（`0` 成功，非 `0` 报错或未命中）；`#` 为注释行 |

- **4 个终端保命快捷键**：
  1. `Tab`：自动补全文件名与路径，防止手敲拼错；
  2. `↑` / `↓`：上下翻找刚才执行过的历史命令；
  3. `Ctrl + C`：**紧急中止**卡住或误启动的当前命令（注意：在终端里不是复制文字！）；
  4. `q`：当 `git diff` / `git log` 底部出现 `:` 或 `(END)` 触发分页卡住时，按一下英文 `q` 立刻退回命令行（`clear` 或 `Ctrl + L` 清屏）。

## 2. 终端与学员仓库初始化（宿主机）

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

## 3. Git 忽略规则与本地提交（宿主机）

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

## 4. Docker 隔离桌面生命周期（宿主机）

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

## 5. 宿主与容器双环境边界

| 运行位置 | Python 路径 | 用途 |
|---|---|---|
| 宿主机学员仓库 | `.venv/bin/python` | `check_env.py`、`python_basics.py`、`works.py`、`topics.py`、Playwright、Git、`grade.py` |
| 沙箱桌面终端 | `/config/cua-venv/bin/python` | `lab_input.py` 及后续容器内 PyAutoGUI 脚本 |
