"""W7 · curl_cffi 直取 demo —— TLS 指纹拟态，无浏览器取数。

很多数据其实有接口（ajax/JSON）或纯数据（RSS），根本不用渲染整个页面。
curl_cffi 像普通 requests 一样发请求，但把 TLS/JA3、HTTP2 指纹伪装成真实 Chrome，
握手阶段就不容易被一眼拦。无浏览器 = 快、省内存。

⚠️ 合规：只在「自己的号被风控误伤」这类合法场景用；不绕付费墙、不爬禁止的站。
⚠️ 版本：curl_cffi 维护活跃，impersonate 支持的浏览器选项会更新——用泛名 "chrome"
   自动对齐最新，别写死版本号。跑前：pip install curl_cffi（Python 3.10+）。
"""
from __future__ import annotations

from curl_cffi import requests as cf


def ja3_of(resp) -> str | None:
    """取回显站返回的 JA3。先 raise_for_status：非 200 直接抛，别让 .json() 吞掉错误。"""
    resp.raise_for_status()
    value = resp.json().get("ja3_hash")
    return value if isinstance(value, str) else None


def main() -> None:
    # 对照实验：普通请求 vs 指纹拟态。同一个公开接口，看握手层差别。
    url = "https://tls.browserleaks.com/json"   # 回显你的 TLS 指纹（公开、可换）

    try:
        # 1) 不拟态：暴露的是 Python/curl 的握手指纹
        plain = cf.get(url, timeout=20)
        print("不拟态 JA3：", ja3_of(plain))

        # 2) impersonate="chrome"：对齐最新 Chrome 的 JA3/HTTP2
        faked = cf.get(url, impersonate="chrome", timeout=20)
        print("拟态 Chrome JA3：", ja3_of(faked))
    except Exception as e:
        # 回显站限流 / 改版 / 返回非 JSON 都可能炸——给清楚提示，换个回显站再试
        print(f"请求失败（站点可能限流或改版，换个 TLS 回显站再试）：{e}")
        return

    # 真实授权接口同理：仅在平台协议允许范围内带自己的 cookie 请求接口
    # data = cf.get(api, impersonate="chrome", cookies=my_cookie, timeout=10).json()


if __name__ == "__main__":
    main()
