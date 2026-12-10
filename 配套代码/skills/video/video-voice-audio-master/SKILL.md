---
name: video-voice-audio-master
description: 当用户需要把口播定稿合成为本人授权复刻音色配音（零漂移字级时间戳），或对真人录音/TTS 干声执行广播级人声均衡压缩、-16 LUFS 响度标准化、背景音乐智能闪避（Sidechain Ducking）及转场音效对齐，生成唯一完整配乐母带时使用。触发词：/video-voice-audio-master、合成配音、音频混音母带、背景乐自动压低、加转场音效。
---

# video-voice-audio-master：本人复刻配音、广播级人声闪避混音与唯一完整配乐母带

很多技术同学画面做得挺干净，一打开声音却瞬间露怯：要么用了全网烂大街的免费电子配音被观众一秒划走，要么分段拼 MP3 导致片尾字幕比声音慢半秒，要么背景音乐跟人声打架听不清字。本技能把**「本人复刻音色零漂移合成（`volc_tts_client.py`）」**与**「广播级人声处理 + BGM 自动闪避 + 动作音效混音（`audio_master_mix.py`）」**串成一条确定性音频产线。

## 1. 两条硬约束（全程遵守）

1. **只出唯一一份「完整配乐版」母带（`audio_master_full.m4a`）**：
   视频交付与打包全程**只生成带背景配乐与动作音效的完整配乐母带**。除非用户当次明确点名要求，**不要额外生成、保留或打包“纯人声无配乐版”**，既省去双份封装耗时，也彻底杜绝上架时选错半成品音轨。
2. **TTS 配音只允许本人授权复刻音色（`S_` 开头）+ 凭据仓库外隔离**：
   不用真人原声录音而走语音合成时，`volc_tts_client.py` 硬性拦截非 `S_` 开头的公共官方音色；API 密钥只存放在仓库外 `~/.config/cuaip-tts/config.json`（权限 `0600`），且成片发布时按平台规范主动勾选「内容由 AI 生成」。

## 2. 环节一：本人复刻音色 PCM 零漂移合成（真人实录干声可跳至环节二）

务必喂入已由 `publish_check.py` 或 `ip-de-ai-lint` 转换好符号读法的 **`script.tts.txt`**（例如 `0.80 g/100mL` 已转为 `零点八克每百毫升`）：

```bash
MATERIALS="${MATERIALS:-$HOME/cua_class_code}"

# 首次配置（保存在 ~/.config/cuaip-tts/config.json）并自检
python3 "$MATERIALS/配套代码/skills/tools/volc_tts_client.py" config \
  --api-key "你的火山豆包语音UUID密钥" \
  --speaker "S_你的本人复刻音色ID"
python3 "$MATERIALS/配套代码/skills/tools/volc_tts_client.py" doctor

# 拉取 24kHz 无损 PCM，自动将 >0.22s 的慢停顿裁紧并同步前移字级时间戳，输出干声与 words.json / srt
python3 "$MATERIALS/配套代码/skills/tools/volc_tts_client.py" say \
  outputs/script.tts.txt \
  --out-prefix outputs/audio/vocal_raw \
  --max-gap 0.22
```

合成后必须用 1.25 倍速从头到尾人工复听一遍，核对标准编号、多音字与句尾收音无误后再进入混音。

## 3. 环节二：广播级人声美化、BGM 智能闪避（Ducking）与动作音效对齐

拿到真人实录干声（或上面复听通过的 `vocal_raw.mp3`）后，调用配套确定性混音脚本 `audio_master_mix.py`，一次完成四项音频工程处理：
1. **人声清晰度链**：`80Hz` 高通滤波滤除桌面低频震动闷声 → `210Hz` 微补温暖度 + `3.2kHz` 提亮咬字清晰度 + `6.6kHz` 柔和压制刺耳齿音 → `2.4:1` 动态压缩抚平忽大忽小的音量 → **EBU R128 `-16.0 LUFS` 响度标准化**（手机外放不炸耳、不嫌轻）；
2. **背景音乐智能闪避（Sidechain Ducking）**：铺入克制的纯器乐 BGM（带淡入淡出），人声一开口 BGM 自动平滑压低退到人声背后，人声停顿换气时 BGM 微微回升托住节奏，不抢人声咬字；
3. **按时间轴混入轻量动作音效（可选 `--sfx-json`）**：在关键转场或高亮卡片弹出帧（对照 `timeline.json` 秒点）精准叠入低音量提示音效，声画严丝合缝；
4. **导出唯一 `48kHz / 320kbps AAC` 完整配乐母带**：

```bash
python3 "$MATERIALS/配套代码/skills/tools/audio_master_mix.py" \
  --vocal outputs/audio/vocal_raw.mp3 \
  --bgm assets/bgm_ambient.mp3 \
  --out outputs/audio/audio_master_full.m4a
```

（若手头暂无现成纯音乐文件，也可传 `--auto-ambient-bgm` 由脚本按干声时长自动生成一段极简温暖和弦环境底铺，确保成片永远具备干净的完整配乐质感。）
