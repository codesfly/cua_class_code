# 浏览器反检测与稳定性速查（第 3 周选修）

> **选修，知情选择**：主线遇到风控的默认动作是停下、转人工处理。这里整理了常见的识别原理与工具供了解，是否采用由你自行判断。使用前先读 选修讲义，先想清楚“谁的账号、平台协议怎么规定、出现封禁能否承受”三个问题。判分和结营不考这部分。

> **合规先行**：以下仅用于「本人合规账号遇到误判排查」等合法场景；不绕付费墙、不采集禁止站点、不碰打码灰产。**单一工具都只能处理某一层特征，需配合会话隔离、合理访问频率与人工核验使用。**

## 方案一 · curl_cffi：TLS 指纹拟态，无浏览器取数

```python
from curl_cffi import requests as cf

# impersonate="chrome"：对齐最新 Chrome 的 TLS/JA3/HTTP2 指纹（用泛名，别写死版本号）
resp = cf.get(url, impersonate="chrome", timeout=10,
              cookies=my_cookie,            # 带本人登录后的 cookie
              params={"type": "uid", "value": uid})
resp.raise_for_status()
data = resp.json()                          # 接口直接拿 JSON，不开浏览器
```

- 只适合「走授权接口或纯数据响应就能拿到」的场景；需要登录交互或前端动态渲染的页面，改用浏览器。
- 动静分开：静态结构化取数用接口客户端省开销，动态页面交互交给浏览器。

## 方案二 · Camoufox：浏览器层内核级改指纹

```python
import os
from camoufox.sync_api import Camoufox      # 旧 launcher 已弃用，用 Python 库

with Camoufox(headless=True) as browser:    # 内核级改指纹的 Firefox，兼容 Playwright API
    # ~ 不自动展开：库收到的是普通字符串，先 expanduser 成绝对路径（会话文件不要提交进 Git）
    state = os.path.expanduser("~/.cua-sessions/auth_state.json")
    ctx = browser.new_context(storage_state=state)
    page = ctx.new_page()
    page.goto("https://example.com")
```

- 注意：截至 2026-07，官方 checkpoint release 为 `v150.0.2`，稳定 PyPI 包装包可能不同步；用前核对 release、`pip show camoufox` 并跑目标架构基础测试。若在 arm64 环境无法运行，可改在 x86 环境体验或跳过选做。
- 对照：Playwright Stealth 仅在 JS 层打补丁，对新版检测大多已失效；闭源 ruyiPage 无法审计源码，不建议依赖。

## 进阶参考 · nodriver：原生 CDP 直发，减少驱动层特征

```python
import nodriver as uc                       # 注意 AGPL-3.0 协议：商用前先确认法务合规

async def main():
    browser = await uc.start()              # 不经 WebDriver，直连 CDP
    page = await browser.get(url)
```

- 对部分驱动层特征检测躲避效果较好，但纯无头模式不够稳定，也不能直接无缝替换 Playwright 代码。
- 同类派生项目（如 zendriver、patchright）迭代变化较快，同样不要单一押注。

## 选型：动静结合

| 要什么 | 用哪条 |
|---|---|
| 纯结构化数据 / 有接口 | `curl_cffi` 或标准 HTTP 客户端直取（开销最小） |
| 要网页渲染 / 要表单交互 | Playwright 浏览器；确有合规测试需求再了解 Camoufox |
| 驱动层特征对比（进阶了解） | nodriver（注意 AGPL 协议与无头稳定性限制） |
| 验证码与异常挑战 | **立即停手转人工完成**（严禁绕过验证码或接入打码灰产） |

## 配套措施（组合使用，非万能方案）

- 真实家庭/办公网络环境 · 会话状态持久化（衔接第 2 周 Playwright `storage_state`，严禁进 Git） · 多账号目录隔离 · 遇到验证码一律由人工处理。
