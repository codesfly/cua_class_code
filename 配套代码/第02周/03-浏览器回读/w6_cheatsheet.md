# 第 02 周速查 · Playwright 定位器与 Browser-use 对照

手写 Playwright（精确控制）+ 会话复用 + Browser-use（AI 增强），各留最小片段。

## Playwright 定位器（优先 role/label/text，别用脆的 CSS/XPath）

```python
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)   # 起步有头看着调
    page = browser.new_page()
    page.goto("https://example.com")

    page.get_by_role("link", name="More information").click()  # 按 role+name 定位（与桌面无障碍树一致）
    page.get_by_label("账号").fill("demo-cua@qq.com")           # 按标签填
    page.get_by_text("登录").click()                            # 按可见文字
    print(page.title())
    # auto-wait：定位器自带等待，别加裸 sleep；非要等用：
    # from playwright.sync_api import expect; expect(page.get_by_text("收件箱")).to_be_visible()
    browser.close()
```

## storage_state 会话复用（首登存、无头复用）

```python
import os
from pathlib import Path

# 首登：有头，人工完成登录，存会话（默认放进受 .gitignore 保护的 .playwright/ 或仓库外目录）
state_path = Path(".playwright/auth_state.json")
state_path.parent.mkdir(parents=True, exist_ok=True)
ctx = browser.new_context()
ctx.new_page().goto("https://example.com")
input("登录完成后回车…")
# 若使用 ~ 路径，库不会自动展开，需先 os.path.expanduser
ctx.storage_state(path=os.path.expanduser(str(state_path)))

# 之后：无头，带着上次的登录态
ctx = browser.new_context(storage_state=os.path.expanduser(str(state_path)))
```

> 会话文件 = 登录凭证，**不要提交进 Git**；`.env` 与 `.playwright/` 均由 `.gitignore` 挡在仓库外。

## Browser-use（AI 增强，版本快、以官方文档为准）

```python
import asyncio
from browser_use import Agent, ChatDeepSeek

async def main():
    agent = Agent(
        task="打开 example.com，点进 More information 链接并读出页面标题",
        llm=ChatDeepSeek(model="deepseek-flash"),
        use_vision=False,  # 纯文本路线：用 DOM / AX，不读截图
    )
    await agent.run(max_steps=30)   # 必给步数上限，别让它烧 token

asyncio.run(main())
```

## 何时用哪种

| 场景 | 选哪种 |
|---|---|
| 页面稳定、天天跑、要可靠 | 手写 Playwright |
| 页面未知 / 常变 / 一次性 | Browser-use（AI 找） |
| 要省 token、要快 | 手写 / 直接 API |
| 不会写 selector、快速原型 | Browser-use 先跑，再固化成手写 |

> 习惯：**AI 先探路，手写来固化**；**有明确接口就优先走接口，需要渲染交互再开浏览器**。
