# CUA 6周实战训练营 · 配套代码仓库

本仓库仅包含 **《CUA 6周实战训练营》** 的纯配套代码、贯穿实战项目与学员自查工具，目录结构与课内 `$MATERIALS` 环境变量保持一致：

- [`配套代码/`](配套代码/README.md)：按 **第 01 周–第 06 周** 组织的分模块脚本、隔离沙箱配置、速查表、依赖清单与离线单测
- [`配套代码/skills/`](配套代码/skills/README.md)：跨端通用 `5+4` 内容与代码化视频制作 AI 工作流 Skill 包（支持 Claude Code / Codex / Gemini CLI / Cursor / 纯网页端 Projects 与独立 `.zip` 打包）
- [`实战案例/05-IP工作助手/`](实战案例/05-IP工作助手/README.md)：6 周贯穿项目（IP 工作助手、查证助手与录屏/草稿箱工具）
- [`配套代码/grading/`](配套代码/grading/README.md)：个人题面生成器（`variant.py`）与每周本地复跑自查脚本（`grade.py`）

---

## 一、快速开始（配置 `$MATERIALS` 与学员仓库）

> 环境建议：Python 3.10+、Git、Docker（Windows 请使用 WSL2）。请通过 `init_project.py` 生成你自己的独立学员仓库，不要直接在本仓库内开发提交。

```bash
# 1. 克隆本仓库并设置 $MATERIALS 环境变量
git clone https://github.com/codesfly/cua_class_code.git
cd cua_class_code
export MATERIALS="$PWD"

# 2. 初始化你的独立学员仓库（示例路径 ~/cua-camp）并建虚拟环境
python3 "$MATERIALS/配套代码/第01周/01-工作台与沙箱/init_project.py" "$HOME/cua-camp"
cd "$HOME/cua-camp"
python3 -m venv .venv
git init && git add -A && git commit -m "初始化工作台"

# 3. 生成个人题面并按周执行本地复跑自查
.venv/bin/python "$MATERIALS/配套代码/grading/variant.py" --student-id 你的学号 --cohort 讲师公布的期次 --repo .
git add variant && git commit -m "个人题面"
.venv/bin/python "$MATERIALS/配套代码/grading/grade.py" --repo . --week 1
```

进入**第 2 周**后，将贯穿项目复制到学员仓库 `lessons/ip_assistant/` 并安装运行依赖：

```bash
cd "$HOME/cua-camp"
cp -R "$MATERIALS/实战案例/05-IP工作助手" lessons/ip_assistant
.venv/bin/python -m pip install -r lessons/ip_assistant/requirements.txt
.venv/bin/python -m playwright install chromium
```

---

## 二、6 周目录导航

| 周次 | 主题 | 配套代码目录 |
|---|---|---|
| **第 01 周** | 工作台、数据筛选、选题池与桌面急停 | [`配套代码/第01周`](配套代码/第01周/README.md)（`01-工作台与沙箱` · `02-作品数据筛选` · `03-选题池与桌面输入`） |
| **第 02 周** | 坐标找图、AT-SPI 无障碍树与浏览器回读 | [`配套代码/第02周`](配套代码/第02周/README.md)（`01-坐标与图像定位` · `02-桌面无障碍树` · `03-浏览器回读`） |
| **第 03 周** | 访问异常、跨应用桥接与工具协议白名单 | [`配套代码/第03周`](配套代码/第03周/README.md)（`01-访问异常与风控选修` · `02-跨应用桥接` · `03-工具协议与循环骨架`） |
| **第 04 周** | 亲手实现最小 Agent 循环与 LangGraph 审批锁 | [`配套代码/第04周`](配套代码/第04周/README.md)（`01-最小Agent循环` · `02-LangGraph状态图与审批`） |
| **第 05 周** | 视觉混合定位、受限容器部署与故障恢复 | [`配套代码/第05周`](配套代码/第05周/README.md)（`01-视觉混合定位` · `02-受限容器部署` · `03-故障恢复加固`） |
| **第 06 周** | 轨迹评测、成本核算与跨业务迁移（`DOC001`） | [`配套代码/第06周`](配套代码/第06周/README.md)（`01-轨迹评测与成本` · `02-跨业务迁移样例`） |

---

## 三、运行离线单元测试

在本仓库根目录执行：

```bash
# 运行全部配套代码离线单测
PYTHONDONTWRITEBYTECODE=1 pytest -p no:cacheprovider 配套代码

# 运行贯穿项目非浏览器单测
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s 实战案例/05-IP工作助手 -p "test_*.py" -v
```
