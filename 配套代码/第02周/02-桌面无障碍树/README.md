# 第 02 周 · 02-桌面无障碍树 · 配套实操

> 对应第 2 周第 03 节，必做要求见 第 2 周综合作业。核心思路：通过控件语义定位，动手前仍需检查唯一性与可用状态，执行后检查实际回读值。

## 前置与运行位置

完成上一节容器环境初始化与坐标实测，保证同一个 DBus 会话中只有一扇课程窗口。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 复制项目并初始化。重开终端先切回 `$HOME/cua-camp` 学员仓库；宿主机用 `.venv/bin/python`，本节 `desktop_lab.py` 与 `desktop_probe.py` 在容器桌面终端使用系统 `/usr/bin/python3` 执行。

## 本节主文件

[贯穿项目/desktop_probe.py](../../../实战案例/05-IP工作助手/desktop_probe.py)。源码在学员仓库 `lessons/ip_assistant/` 副本中运行，不直接修改课程资料原文件。同目录保留三平台对照脚本（`w5_linux_atspi.py` / `w5_mac_ax.py` / `w5_win_uia.py`）供扩展参考，必做任务以本页与贯穿项目为准。

## 运行

```bash
/usr/bin/python3 /lessons/ip_assistant/desktop_probe.py
```

预期：默认位置与窗口拖动后均返回 `verified`；分别加 `--disabled`、`--duplicate` 新开窗口时，探测脚本应主动停止、退出 `1` 且不生成通过回执。

预期失败的命令退出 `1` 后仍要核对未误生成回执文件；不要把后一条成功命令的退出码记到前一条。重跑实验使用新的回执文件名，保留主线 `private/lab/w05-native.json` 供第 3 周跨应用桥接读取。

## 自主修改与验收

把任务 ID 改为 `T-P003`，先测只改窗口端被拒（退出 `1`），再同步调整探测脚本 `--text T-P003` 跑通；保留错误 ID 被拒与修正后通过两条记录。

提交：原生控件读取、窗口移动后通过、禁用/重名阻断和 `T-P003` 改编号正反对照。本周必做统一见 第 2 周综合作业（按个人题面暂存并提交 `outputs/v-run/item.json`、`outputs/v-run/run.json`、`evidence/artifacts/week2/w05-native.json`、4 小节 `evidence/week2.md` 含 AI 使用台账，并用 `grade.py --repo . --week 2` 本地自查）。课堂模拟、真实本地界面、HTTP 协议夹具和云模型分别注明，缺少的验证照实列出。

## 排错顺序

1. 核对当前目录、项目副本、Python 解释器路径（必须为容器 `/usr/bin/python3`）和同一个 `dbus-run-session` 会话。
2. 对照日志区分窗口数量不唯一、控件重名或缺失、控件禁用、后置回读状态不符。
3. 只修当前原因，用新回执文件名复验；不能删除校验或手工修改 JSON 状态。

技术参考：[AT-SPI2 官方说明](https://www.freedesktop.org/wiki/Accessibility/AT-SPI2/)。
