# W4 · 坐标与图像驱动桌面 · 配套实操

> 对应 6 周课第 2 周（02–04 节），主线作业见 第 2 周综合作业。能力主线：坐标是操作入口，控件回读才是结果证据。

## 前置与运行位置

完成 W3 数据链和沙箱。先按项目 README 安装 GTK、AT-SPI、xdotool，打开原生课程窗口，测量真实坐标。

按 [贯穿项目 README](../../../实战案例/05-IP工作助手/README.md) 首次复制项目、安装依赖并初始化。重开终端先回 W1 学员仓库；宿主用 `.venv/bin/python`，桌面命令只在容器执行。

## 本周主文件

[贯穿项目/desktop_coordinates.py](../../../实战案例/05-IP工作助手/desktop_coordinates.py)。本周源码在学员 `lessons/ip_assistant/` 副本中编辑，不直接改课程原文件。旧扩展参考脚本保留在同目录供对照，当前必做以本页为准。

## 运行

W4 需要实测坐标，命令参数与位置按项目 README 的原生桌面步骤填写，不复制别人的坐标。

先测输入框再测按钮；每次 `read` 输入你刚测得的两个整数，用空格分隔。最后一条有 3 秒切窗时间，随后检查活动窗口，倒计时与焦点要求见项目 README。

```bash
/config/cua-venv/bin/python -c 'import time, pyautogui; time.sleep(5); print(pyautogui.position())'
read -r ENTRY_X ENTRY_Y
/config/cua-venv/bin/python -c 'import time, pyautogui; time.sleep(5); print(pyautogui.position())'
read -r BUTTON_X BUTTON_Y
/config/cua-venv/bin/python /lessons/ip_assistant/desktop_coordinates.py --x "$ENTRY_X" --y "$ENTRY_Y" --button-x "$BUTTON_X" --button-y "$BUTTON_Y" --receipt /work/w04-native.json
```

预期：坐标正常时 verified；把输入坐标改成按钮位置，会先产生错误/空值，必须识别为 mismatch 或无正确回执。

期望失败的命令退出 1 后仍要检查输出文件或数据库；不要把后一条成功命令的退出码记到前一条。重跑产物用新的证据名，初始化用新的运行目录；审批 hash 从本次 waiting 输出取得，不填旧值。

## 自主修改与验收

移动窗口后重新测量两组坐标，用新回执名跑通；解释原坐标为什么失效。

提交：坐标记录、正常与错误回读、窗口移动前后证据。**6 周课必做**统一见 第 2 周综合作业（按个人题面提交 `evidence/artifacts/week2/w04-native.json`、4 小节 `evidence/week2.md` 含 AI 使用台账，并以 `grade.py --repo . --week 2` 自查）。课堂模拟、真实本地界面、HTTP 协议夹具和云模型分别注明，缺少的验证照实列出。

## 排错顺序

1. 核对当前目录、项目副本、Python 路径和本周前置文件。
2. 对照日志区分定位失败、任务身份不符、权限或内容变化、后置验证失败。
3. 只修当前原因，以新证据运行复验；不能删除校验、关闭急停或手工修改通过状态。

技术参考：[本周官方资料](https://pyautogui.readthedocs.io/en/latest/)。
