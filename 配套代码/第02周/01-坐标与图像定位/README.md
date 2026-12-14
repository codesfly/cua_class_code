# 第 02 周 · 01-坐标与图像定位 · 配套实操

> 对应第 2 周第 02 节，必做要求见 第 2 周综合作业。核心思路：坐标只是操作入口，控件回读才是结果证据。

## 前置与运行位置

已完成第 1 周数据筛选与选题导出（`$HOME/cua-camp/outputs/topic.md`），本机已安装 Docker Desktop。按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 首次复制项目到 `lessons/ip_assistant/`、安装宿主机 `.venv` 依赖并初始化 `outputs/ip-run`。

首次启动 `sandbox/docker-compose.yml` 隔离桌面容器后，先在容器桌面终端安装 GTK3、AT-SPI、`xdotool`、`python3-tk`、`python3-venv`、`scrot`，补齐 `/config/.Xauthority`，创建 `/config/cua-venv` 并安装 `pyautogui==0.9.54` 与 `pillow`：

```bash
sudo apt-get update
sudo apt-get install -y python3-gi python3-pyatspi gir1.2-gtk-3.0 xdotool dbus-x11 python3-tk python3-venv scrot
test -f /config/.Xauthority || touch /config/.Xauthority
python3 -m venv /config/cua-venv
/config/cua-venv/bin/python -m pip install pyautogui==0.9.54 pillow
```

重开终端先切回 `$HOME/cua-camp` 学员仓库；宿主机命令使用 `.venv/bin/python`，桌面键鼠命令只在容器桌面终端内执行。

## 本节主文件

[贯穿项目/desktop_coordinates.py](../../../实战案例/05-IP工作助手/desktop_coordinates.py)。源码在学员仓库 `lessons/ip_assistant/` 副本中运行，不直接修改课程资料原文件。同目录保留 `autogui_kit.py`、`w4_demo.py`、`w4_homework.py`、`w4_xpad_visual.py` 供扩展练习参考，必做任务以本页与贯穿项目为准。

## 运行

本节需要现场实测坐标，不要照抄别人的坐标数字。先测输入框再测按钮；每次 `read` 输入刚测得的两个整数（空格分隔）。最后一条命令有 3 秒切窗时间，随后检查活动窗口与坐标范围。

```bash
/config/cua-venv/bin/python -c 'import time, pyautogui; time.sleep(5); print(pyautogui.position())'
read -r ENTRY_X ENTRY_Y
/config/cua-venv/bin/python -c 'import time, pyautogui; time.sleep(5); print(pyautogui.position())'
read -r BUTTON_X BUTTON_Y
/config/cua-venv/bin/python /lessons/ip_assistant/desktop_coordinates.py --x "$ENTRY_X" --y "$ENTRY_Y" --button-x "$BUTTON_X" --button-y "$BUTTON_Y" --receipt /work/w04-native.json
```

预期：坐标正常时返回 `verified`；把输入坐标故意改成按钮位置会产生错误或空值，脚本识别为 `mismatch` 或无通过回执并退出 `1`。

预期失败的命令退出 `1` 后仍要核对输出文件；不要把后一条成功命令的退出码记到前一条。重跑实验使用新的回执文件名，重新初始化使用新的运行目录。

## 自主修改与验收

拖动练习窗口换一个位置，重新测量两组坐标并用新回执文件名跑通；说明原坐标为什么失效。

提交：坐标记录、正常与错误回读、窗口移动前后对比证据。本周必做统一见 第 2 周综合作业（按个人题面暂存并提交 `outputs/v-run/item.json`、`outputs/v-run/run.json`、`evidence/artifacts/week2/w04-native.json`、4 小节 `evidence/week2.md` 含 AI 使用台账，并用 `grade.py --repo . --week 2` 本地自查）。课堂模拟、真实本地界面、HTTP 协议夹具和云模型分别注明，缺少的验证照实列出。

## 排错顺序

1. 核对当前目录、项目副本、Python 解释器路径和前置文件。
2. 对照日志区分定位失败、任务身份不符、焦点或边界拦截、后置回读失败。
3. 只修当前原因，用新回执文件名复验；不能删除校验、关闭急停或手工修改通过状态。

技术参考：[PyAutoGUI 官方文档](https://pyautogui.readthedocs.io/en/latest/)。
