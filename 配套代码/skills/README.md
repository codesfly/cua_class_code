# CUAIP 实战训练营 · 内容与代码化视频全链路工作流 Skill 包（5+4 跨工具通用版）

本目录将我们日常实盘使用的**「内容策划写作 + 代码化视频导演与渲染」**全套本地工作流，脱敏重构成一套跨 AI 工具通用的模块化技能包。整套工具分成上下半场：
- **上半场（`core/` 5 个内容 Skill）**：解决选题收敛、短视频口播与公域图文长文初稿顺写、保真去 AI 味、封面标题包装、以及发前盲预测哈希封存与 `T+3` 单变量复盘；
- **下半场（`video/` 4 个视频制作 Skill + 确定性引擎）**：解决多场景 Vibe 视频美学、物理空间镜头语言与六大传播心理学编排（去 AI 廉价视觉、峰值速度匹配切、双通道编码与峰终速查卡）、真人出镜与实机录屏对齐包装（`stable-ts` 词级强制对齐、零遮挡毛玻璃悬浮 UI 卡、人像抠像背后高潮大字 `drop / rail / embed`）、本人复刻音色配音与广播级 `-16 LUFS` 智能闪避配乐母带、以及 `window.renderAt(t)` 确定性逐帧寻帧渲染与 Google Colab 云端高清出片。

> **详细设计拆解与自学教程**：请配套阅读课程选修专章《AI 内容与视频制作工作流实战：从选题、长文到代码出片每一步为什么这么做》。
> **判分边界说明**：本技能包用于辅助你的真实账号日常创作与第 6 周主业效率迁移，**不参与也不替代**每周 `grade.py` 代码必做判分与阶段现场只读验收。

---

## 一、目录结构与全链路地图

```text
配套代码/skills/
├── README.md                              # 本说明文档
├── install_skills.py                      # 跨端安装器（支持 --tier core|video|all，兼容四端 CLI/IDE + 网页端 + ZIP 打包）
├── 00-account-profile/                    # 【必做第一步】个人账号底座模板（未填写前安装器会主动拦停）
│   ├── account-profile.template.md        # 赛道边界、禁用词、风格代号与本人 3 段说话/写作原话样本
│   ├── experience-pool.template.md        # 真实核对/采购/业务踩坑经历台账（防 AI 虚构第一人称经历）
│   ├── style-presets.md                   # 6 套跨赛道开箱即用视觉与动效风格预设库 + 参考图提取法
│   └── examples/                          # Track B 食品与日用品标准核对填写示范
├── core/                                  # 【上半场：内容策划、写作与复盘 5 个 Skill】
│   ├── ip-topic-seed/                     # 1. 选题收敛、大众日常词入口评估（EW）与候选池防重
│   ├── ip-script-craft/                   # 2. 口播 × 公域图文长文双模式顺写初稿与五道留存门禁修剪
│   ├── ip-de-ai-lint/                     # 3. 信息守恒去 AI 味、段首连读检查与正字/配音双稿输出
│   ├── ip-cover-pack/                     # 4. 封面七选一视觉概念、不抄标题短字与合规上架包
│   └── ip-predict-retro/                  # 5. 发前五行盲预测 SHA-256 封存与 T+3 自然流量单变量复盘
├── video/                                 # 【下半场：视频导演、特效、混音与代码渲染 4 个 Skill】
│   ├── video-storyboard-motion/           # 6. 多场景 Vibe 视频美学、物理镜头匹配切与传播心理学分镜（消除 PPT 感）
│   ├── video-talking-head-fx/             # 7. 真人出镜/实机录屏：去重粗剪、词级对齐、悬浮 UI 卡与人像抠像字幕
│   ├── video-voice-audio-master/          # 8. 本人复刻配音、-16 LUFS 人声美化与 BGM 智能闪避唯一完整配乐母带
│   └── video-code-render/                 # 9. window.renderAt(t) 确定性寻帧、关键帧 QA 与多进程/Colab 云端出片
├── templates/                             # 最小可运行动态视频舞台样板（自带峰值横推转场与安全区标记）
│   ├── minimal-video-stage.html
│   └── minimal-timeline.json
└── tools/                                 # 配套 5 个本地确定性 Python 校验与渲染脚本
    ├── prediction_lock.py                 # 盲预测 SHA-256 指纹封存与防事后篡改核验
    ├── volc_tts_client.py                 # 本人复刻音色（S_）PCM 零漂移合成与停顿紧缩客户端
    ├── audio_master_mix.py                # 广播级人声均衡压缩 + Sidechain Ducking 闪避混音母带生成
    ├── stage_geometry_audit.py            # 16:9 / 9:16 动态画板 DOM 边界与零碰撞几何审计
    └── deterministic_render.py            # 确定性契约检查、关键帧快照抽检与多协程 BT.709 视频封装引擎
```

---

## 二、3 分钟快速安装（同时支持本地四大工具与纯网页端 AI）

假设你的配套代码目录为 `$MATERIALS`（例如 `$HOME/cua_class_code`），个人练习仓库为 `$HOME/cua-camp`：

### 第一步：初始化并填写个人底座（防同质化门禁）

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
