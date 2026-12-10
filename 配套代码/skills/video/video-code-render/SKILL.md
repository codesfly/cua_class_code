---
name: video-code-render
description: 当用户已准备好动态视频 HTML 舞台（支持 window.renderAt(t) 寻帧契约或 HyperFrames 时间轴）、timeline.json 与唯一完整配乐母带 audio_master_full.m4a，需要执行 DOM 几何零压线审计、抽检关键帧快照，并在本机多进程或推送 Google Colab 云端渲染高清 BT.709 MP4 成片时使用。触发词：/video-code-render、渲染视频、抽检视频关键帧、Colab 云端渲染、HTML转视频。
---

# video-code-render：确定性时间轴寻帧渲染、关键帧 QA 与 Colab 云端高清出片

用网页技术（HTML / CSS / Canvas / SVG / GSAP）做视频，如果直接拿录屏软件去录浏览器实时播放，机器一卡就会掉帧、定时器会漂移、音画经常错开。代码化出片的核心做法只有一条：**让页面脱离真实流逝的挂钟时间，变成一个纯数学时间函数 `window.renderAt(t)`**。渲染器想要第 `135` 帧，就告诉页面“把画面定格在 `t = 4.500` 秒”，截完图再走下一帧，不管电脑快慢，渲出来的每一帧时间位置都准确对齐、不会掉帧。

## 1. 视频舞台 HTML 的 4 项基本要求（编写 `stage.html` 时核对）

编写或检查动态视频舞台（可参考技能包自带的最小可运行样板 `templates/minimal-video-stage.html`）时，必须满足：
1. **暴露全局寻帧入口 `window.renderAt(t_sec)`**（或 HyperFrames 暂停时间轴 `window.__timelines`）：传入任意秒数 `t_sec`，页面立即同步计算出当前哪一幕在场、卡片位移缩放停在哪个精确插值、哪一句单行字幕亮起，并把 `window.__stageReady = true` 置位；
2. **禁用一切非确定性时间源**：页面脚本内**严禁使用 `Date.now()`、`setInterval`、`setTimeout` 驱动动画，严禁使用未固定种子的 `Math.random()` 或无限循环 `repeat: -1`**；所有动画位置只能是 `t_sec` 的纯函数（或 `paused: true` 的 GSAP 时间轴执行 `tl.seek(t_sec)`）；
3. **全部字体、图片与脚本本地化，且禁用 `<iframe>` 与冲突 `transform`**：
   - 不引用外网 CDN；**严禁用 `<iframe>` 嵌入网页**（寻帧渲染器无法驱动 iframe 内部时间，渲染会冻结或白屏，一律改用本地分层高清截图）；
   - 同一 DOM 节点不叠加两条冲突的 `transform` 动画（如需“入场位移 + 持续微推放大”，拆成外层包裹 `div` 管入场、内层元素管持续微推），暂停时间轴内一律写明双端状态的 `fromTo()`；
   - CSS 过渡明确指定具体属性，不使用 `transition: all`。
4. **`#root` 不透明底色 + 首帧零空等**：`t = 0.00s` 首帧直接呈现完整可读主画面（非内容片头帧 `<= 0.5s`），末句结束后隔 `0.22–0.25s` 顺接落款签名。

## 2. 渲染前两步快速检查（确认无误再跑全片渲染）

一条 2 分钟 `30fps` 视频共有 `3,600` 帧。在花时间跑全量帧之前，先花 5 秒完成两步检查：

### 检查一：全步骤 DOM 安全区与零碰撞几何检查
```bash
MATERIALS="${MATERIALS:-$HOME/cua_class_code}"
cd "$HOME/cua-camp"

.venv/bin/python "$MATERIALS/配套代码/skills/tools/stage_geometry_audit.py" \
  --html outputs/video/stage.html \
  --ratio 16:9 \
  --browser \
  --json-out outputs/video/geometry-audit.json
```
核验所有 `[data-audit]` 节点守住 `1920×1080` 安全框（`top >= 90, left >= 150, right <= 1690, bottom <= 860`，底部署名条 `y: 876–940`），零文字裁切溢出、零卡片重叠碰撞（退出码 `0` 才放行）。

### 检查二：关键帧快照抽检（`--qa-only` 3 秒查看每幕与转场）
```bash
.venv/bin/python "$MATERIALS/配套代码/skills/tools/deterministic_render.py" \
  --html outputs/video/stage.html \
  --timeline outputs/video/timeline.json \
  --qa-only \
  --out-dir outputs/video/qa_shots
```
打开 `outputs/video/qa_shots/` 抽查每幕落定帧与转场峰值帧：确认中文字体无方框乱码、转场接缝无刺眼白闪、高亮色清晰可读。

## 3. 两条全量高清出片通道（只封装唯一完整配乐版）

### 通道 A：本机多进程并行寻帧渲染（适合 1–2 分钟短片或本地 `720p/1080p` 交付）
调用 `deterministic_render.py` 启动本地静态服务与多路并发 Playwright Chromium 工作协程，逐帧调用 `renderAt(t)` 截帧，并调用 `ffmpeg` 按 **`BT.709` 标准色彩空间 + `yuv420p` + `+faststart` + `audio_master_full.m4a`** 一键封装完整配乐版 MP4：

```bash
.venv/bin/python "$MATERIALS/配套代码/skills/tools/deterministic_render.py" \
  --html outputs/video/stage.html \
  --timeline outputs/video/timeline.json \
  --audio outputs/audio/audio_master_full.m4a \
  --output outputs/video/EP01-完整配乐版.mp4 \
  --workers 4
```

### 通道 B：Google Colab 多核 CPU 云端渲染与立即关机（适合 2K 高清或 3 分钟以上较长视频）
先在本地用 `--scale 0.667` 快速跑一版 `720p` 确认音画节奏无误后，不用笔记本硬跑几千帧高清渲染（网页 + `libx264` 吃多核 CPU 与内存，无需昂贵 GPU，开 `--high-mem` 8 核 CPU 实例最划算）：
1. **打最小运行包**：仅把 `stage.html`、本地 `assets/`、`timeline.json`、`audio_master_full.m4a` 与 `deterministic_render.py` 打进 `bundle.zip` 上传（不塞 `.venv` 或原始大 `.wav`）；
2. **安装 Linux 开源中文字体**：在 Colab 执行 `apt-get install -y fonts-noto-cjk fonts-noto-cjk-extra ffmpeg && fc-cache -f` 后运行 `deterministic_render.py --workers 6`；
3. **拉回核验并当场关停云主机（硬性要求）**：`colab download` 拉回成品 MP4 并用 `ffprobe` 核验视频流、音轨与时长正常后，**立即运行 `colab stop -s <会话名>` 并通过 `colab sessions` 确认 `Active assignments: 0`**，不要留空转实例扣费。
