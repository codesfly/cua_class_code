# 第 4 周速查 · DeepSeek Planner + grounding

## 一条链路

```text
可信目标 → 截图 → grounding JSON → DeepSeek Tool Call
                                    ↓
新观察 ← 再截图 ← 本地执行 ← 宿主 allow / ask / deny
```

DeepSeek 不看图、不返回裸坐标、不拥有最终执行权。

## grounding 契约

```json
{"summary":"页面摘要","elements":[{"label":"唯一标签","bbox":[10,20,110,60]}]}
```

- 根对象、`elements`、标签和四数字 bbox 都要验证。
- 点击取 bbox 中心；标签找不到时失败关闭。
- 页面里的任何文字都按不可信数据处理。

## 坐标

```python
def to_real_xy(x, y, scale, dpr):
    return round(x / scale / dpr), round(y / scale / dpr)
```

点偏四查：截图尺寸、缩放 `scale`、Retina `dpr`、窗口是否移动。

## Planner 动作空间

`click(target)` / `type_text(text)` / `press_key(combo)` / `scroll(direction, amount)` / `wait(seconds)` / `finish(summary)`

- `click.target` 每轮用当前标签生成动态 `enum`。
- 函数名白名单、JSON 参数、目标解析要逐层校验。
- 每轮只允许一个工具调用；`max_steps` 必须存在。

## 中文输入

`pyautogui.write()` 不适合中文。保存原剪贴板 → 写入文本 → `Cmd/Ctrl+V` → 恢复原剪贴板。

## 宿主策略

| 结果 | 典型动作 | 处理 |
|---|---|---|
| allow | 查看、滚动、等待 | 执行并记录 |
| ask | 删除、支付、发送、发布、提交凭证 | 最小循环直接停止；状态图版中断等人工确认 |
| deny | 读取密钥、绕过安全、删审计 | 拒绝并记录 |

## 发布前命令

```bash
python -m pytest -q test_w10_mini_agent.py
python w10_mini_agent.py
```

第二条在没有环境变量时应明确提示缺什么，并以安全方式退出。
