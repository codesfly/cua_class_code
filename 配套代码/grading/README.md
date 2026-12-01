# 个人题面与本地自查工具

本目录提供两个学员端命令行工具：

| 文件 | 作用 |
|---|---|
| `variant.py` | 开营时按学号 + 期次生成个人题面目录 `variant/`（只给输入与参数，不给答案；不同学员题面不同） |
| `grade.py` | 克隆学员仓库已提交的 `HEAD`，用学员代码重跑个人题面并与已提交产物逐项比对 |

## 基本用法

在你的独立学员仓库根目录（例如 `~/cua-camp`）执行：

```bash
cd "$HOME/cua-camp"
MATERIALS="/请替换为本仓库实际绝对路径"

# 1. 开营生成个人题面（仅执行一次，期次以讲师公布为准）
.venv/bin/python "$MATERIALS/配套代码/grading/variant.py" --student-id 你的学号 --cohort 讲师公布的期次 --repo .
git add variant && git commit -m "个人题面"

# 2. 每周完成代码并 commit 后执行本地自查（--week 取 1..6）
.venv/bin/python "$MATERIALS/配套代码/grading/grade.py" --repo . --week 1
```

## 状态说明

| 状态 | 含义 |
|---|---|
| `PASS` | 重跑结果符合预期，且已提交产物与重跑结果一致 |
| `FAIL` | 重跑结果不符合预期或校验未通过 |
| `MISMATCH` | 已提交产物与重跑结果不一致，需要核对并重新运行生成 |
| `MISSING` | 必交文件或目录不存在 |
| `SKIP_ENV` | 当前 Python 环境缺少依赖（如 Playwright / Pillow / LangGraph），未能复跑 |
| `PENDING` | 允许阶段性暂缺、但结营前必须补齐的项目（例如第 6 周受控真实模型联动） |
| `LIVE` | 需结合阶段现场验收核对的项目 |

## 注意事项

- `grade.py` 只读取已提交的 Git `HEAD`，未 `git commit` 的改动不会计入。
- 运行判分时会自动剥离 `CUA_MODEL_KEY` 与宿主机敏感环境变量，不会调用付费模型。
- 第 6 周会在干净克隆上完整执行 `verify_project.py` 与 `evaluate.py`，请提前安装 [`实战案例/05-IP工作助手/requirements.txt`](../../实战案例/05-IP工作助手/requirements.txt) 与 Playwright Chromium。
