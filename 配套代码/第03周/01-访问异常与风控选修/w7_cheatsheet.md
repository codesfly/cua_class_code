# W7 语法速查 · 浏览器反检测与稳定性（选修）

> **选修，知情选择**：主线遇到风控的默认动作是停下、转人工。这里整理了常见的识别原理与工具供了解，用不用由你决定。用之前先读 选修讲义，回答“谁的账号、平台协议怎么写、出了事能否承受”三个问题。判分和结营不考这部分。

> **合规先行**：以下只用于「自己的号被风控误伤」这类合法兜底场景；不绕付费墙、不爬禁止站、不教灰产。**所有手段都不是银弹，叠加 + 持续跟进才有效。**

## 方案一 · curl_cffi：TLS 指纹拟态，无浏览器取数

```python
from curl_cffi import requests as cf

# impersonate="chrome"：对齐最新 Chrome 的 TLS/JA3/HTTP2 指纹（用泛名，别写死版本号）
resp = cf.get(url, impersonate="chrome", timeout=10,
              cookies=my_cookie,            # 带自己登录后的 cookie
              params={"type": "uid", "value": uid})
resp.raise_for_status()
data = resp.json()                          # ajax 接口直接拿 JSON，不开浏览器
```

- 只适合「靠接口/纯数据就能拿到」的场景；要登录交互、JS 动态渲染的，回浏览器。
- 动静结合：静态取数用它省开销，动态交互交给浏览器。

## 方案二 · Camoufox：浏览器层内核级改指纹

```python
import os
from camoufox.sync_api import Camoufox      # 旧 launcher 已弃用，用 Python 库

with Camoufox(headless=True) as browser:    # 内核级改指纹的 Firefox，包 Playwright API
    # ~ 不自动展开：库收到的是普通字符串，先 expanduser 成绝对路径（会话文件不要提交进 Git）
    state = os.path.expanduser("~/.cua-sessions/auth_state.json")
    ctx = browser.new_context(storage_state=state)
    page = ctx.new_page()
    page.goto("https://example.com")
```

- ⚠️ 截至 2026-07，官方 checkpoint release 为 `v150.0.2`，稳定 PyPI wrapper 可能不同步；用前核 release、`pip show camoufox` 并跑目标架构 smoke test。arm64 跑不动就 x86 录屏 / 选做。
- 对照：Playwright Stealth 在 JS 层打补丁、Firefox 基本失效；闭源 ruyiPage 不可审计、不押注。

## ★进阶 · nodriver：原生 CDP 直发，消驱动层指纹

```python
import nodriver as uc                       # ⚠️ AGPL-3.0：商用先法务确认

async def main():
    browser = await uc.start()              # 不经 WebDriver，直发 CDP
    page = await browser.get(url)
```

- 2026 对 Cloudflare/Turnstile 躲避最强之一，但纯无头不稳、不是 Playwright drop-in。
- 同类在动：zendriver（fork）、patchright，同样不要只依赖单一工具。

## 选型：动静结合

| 要什么 | 用哪条 |
|---|---|
| 纯数据 / 有 ajax 接口 | curl_cffi 直取（最省） |
| 要渲染 / 要交互 | 浏览器；被拦再上 Camoufox |
| 驱动层被 Cloudflare 秒拦（进阶） | nodriver（注意 AGPL / 稳定性） |
| 验证码 | AI 识别 + **人工兜底**（不教打码灰产） |

## 配套措施（组合使用，非万能方案）

- 住宅代理（真实家庭 IP）· Cookie 持久化（接 W6 storage_state）· 多账号画像隔离 · 验证码人工兜底。
