# CUAIP 实战训练营 · 内容写作与视频制作工作流 Skill 包（5+4 跨工具版）

本目录整理了平时写稿和做视频用到的 **9 个本地 Skill 与 5 个 Python 辅助脚本**（已去掉个人账号信息，兼容命令行工具与网页端对话框）。按制作顺序分为两部分：
- **内容写作与复盘（`core/` 5 个 Skill）**：从查证卡整理选题、写短视频口播稿与图文长文、在不改硬事实的前提下清理机器句式、准备封面短句与标题、记录发布前预测与满 3 天的数据复盘；
- **视频分镜、包装、混音与代码渲染（`video/` 4 个 Skill + 本地脚本）**：多场景动态视频分镜与转场（视频字号排版、速度峰值切换与注意力节奏）、真人出镜与软件录屏包装（`stable-ts` 逐字时间对齐、不挡脸的毛玻璃悬浮提示卡、人物背后的抠像字幕 `drop / rail / embed`）、个人复刻音色配音与 `-16 LUFS` 背景乐自动压低混音、以及 `window.renderAt(t)` 按时间点截图渲染与 Google Colab 云端出片。

> **配套教程**：每一步的设计原因与具体命令，请配合阅读课程选修章节《AI 内容与视频制作工作流：从选题、长文到代码渲染每一步为什么这么做》。
> **判分说明**：本工具包用于辅助日常账号更新与第 6 周业务迁移练习，**不参与也不替代**每周 `grade.py` 自动判分与阶段现场只读验收。

---

## 一、目录结构

```text
配套代码/skills/
├── README.md                              # 本说明文档
├── install_skills.py                      # 安装脚本（支持 --tier core|video|all，兼容四端 CLI/IDE + 网页端 + ZIP 打包）
├── 00-account-profile/                    # 【第一步】个人账号配置模板（未填写前安装脚本会提示停下）
│   ├── account-profile.template.md        # 方向边界、禁用词、风格代号与本人 3 段说话原话样本
│   ├── experience-pool.template.md        # 真实核对/采购/工作经历记录表（防 AI 编造第一人称经历）
│   ├── style-presets.md                   # 6 套预设配色与转场快慢参数 + 参考截图提取方法
│   └── examples/                          # Track B 食品与日用品标准核对填写示范
├── core/                                  # 【内容选题、写作与复盘 5 个 Skill】
│   ├── ip-topic-seed/                     # 1. 选题整理、受众入口宽窄评估（EW）与候选池查重
│   ├── ip-script-craft/                   # 2. 口播与图文长文双模式顺写初稿、五项清单后置修剪
│   ├── ip-de-ai-lint/                     # 3. 信息守恒去 AI 味、段首连读检查与正字/配音双稿输出
│   ├── ip-cover-pack/                     # 4. 7 种封面构图选择、不重复标题的短句与上架核对单
│   └── ip-predict-retro/                  # 5. 发布前五行预测 SHA-256 保存与 T+3 自然流量单变量复盘
├── video/                                 # 【视频分镜、包装、混音与代码渲染 4 个 Skill】
│   ├── video-storyboard-motion/           # 6. 多场景动态视频分镜、视觉字号规范、镜头衔接与注意力节奏
│   ├── video-talking-head-fx/             # 7. 真人出镜/软件录屏：连贯通读去重、逐字对齐、悬浮卡与抠像字幕
│   ├── video-voice-audio-master/          # 8. 个人复刻配音、-16 LUFS 人声处理与背景乐自动压低完整配乐音轨
│   └── video-code-render/                 # 9. window.renderAt(t) 按时间点截图、关键帧抽检与本机/Colab 渲染
├── templates/                             # 最小可运行动态视频舞台样板（含横推切换与安全区标记）
│   ├── minimal-video-stage.html
│   └── minimal-timeline.json
└── tools/                                 # 配套 5 个本地 Python 校验与渲染脚本
    ├── prediction_lock.py                 # 预测段 SHA-256 校验码保存与防改动核对
    ├── volc_tts_client.py                 # 个人复刻音色（S_）原生 PCM 合成与长停顿裁剪客户端
    ├── audio_master_mix.py                # 人声滤波压缩 + Sidechain Ducking 背景乐自动压低混音
    ├── stage_geometry_audit.py            # 16:9 / 9:16 动态画板 DOM 边界与重叠检查
    └── deterministic_render.py            # 页面确定性检查、关键帧快照抽检与多进程 BT.709 视频合成
```

---

## 二、快速安装（支持本地开发工具与网页端对话框）

假设配套代码目录为 `$MATERIALS`（例如 `$HOME/cua_class_code`），个人练习仓库为 `$HOME/cua-camp`：

### 第一步：初始化并填写个人账号配置

```bash
cd "$HOME/cua-camp"
MATERIALS="${MATERIALS:-$HOME/cua_class_code}"

.venv/bin/python "$MATERIALS/配套代码/skills/install_skills.py" \
  --init-profile "$HOME/cua-camp/my-account-profile"
```

打开 `my-account-profile/account-profile.md` 和 `experience-pool.md`，替换所有 `[待填写` 占位项并贴入 3 段本人说话原话（若仅做 2 分钟本地功能体验，可在下方命令加 `--demo-profile`）。

### 第二步：一键安装到 CLI / 编辑器或导出纯网页版

```bash
# 方式 A：安装全部 9 个（5+4）Skill 到本地工具（--tier 可选 core / video / all）
.venv/bin/python "$MATERIALS/配套代码/skills/install_skills.py" \
  --profile-dir "$HOME/cua-camp/my-account-profile" \
  --project-dir "$HOME/cua-camp" \
  --tier all \
  --targets claude,codex,gemini,cursor

# 方式 B：导出自包含 Markdown 指令包供纯网页端（ChatGPT / Claude Projects / Gemini Gems / Grok）使用
.venv/bin/python "$MATERIALS/配套代码/skills/install_skills.py" \
  --profile-dir "$HOME/cua-camp/my-account-profile" \
  --tier all \
  --targets web \
  --web-out "$HOME/cua-camp/outputs/web-ai-skills"
```

---

## 三、本地快速验证视频确定性契约、打包与离线单测

```bash
# 1. 验证自带最小动态视频舞台样板是否符合确定性寻帧契约与静态安全预检
python3 "$MATERIALS/配套代码/skills/tools/deterministic_render.py" \
  --html "$MATERIALS/配套代码/skills/templates/minimal-video-stage.html" \
  --timeline "$MATERIALS/配套代码/skills/templates/minimal-timeline.json" \
  --check-only

# 2. 单独打成干净的 cuaip-skills-pack.zip 下载包
python3 "$MATERIALS/配套代码/skills/install_skills.py" \
  --build-zip "$HOME/Desktop/cuaip-skills-pack.zip"

# 3. 运行离线单元测试
PYTHONDONTWRITEBYTECODE=1 pytest -p no:cacheprovider "$MATERIALS/配套代码/skills/test_skills_pack.py"
```
