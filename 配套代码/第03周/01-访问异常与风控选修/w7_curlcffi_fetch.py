"""第 3 周选修 · curl_cffi 直取演示：TLS 指纹拟态与无浏览器接口取数。

很多结构化数据本身提供公开或本人获授权接口（JSON），不需要渲染整张网页。
curl_cffi 用法接近普通 requests，同时将 TLS/JA3、HTTP2 握手特征对齐常见浏览器，
避免启动完整浏览器的内存开销。

⚠️ 合规：仅在本人合规授权场景下使用；不绕付费墙、不采集禁止站点。
⚠️ 版本：curl_cffi 持续更新，impersonate 支持的浏览器标识以泛名 "chrome" 对齐新版，
   不要写死过时小版本号。跑前：pip install curl_cffi（Python 3.10+）。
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
        # 回显站限流、改版或返回非 JSON 时打印清晰提示，可换其他公开回显站测试
        print(f"请求失败（站点可能限流或改版，换个 TLS 回显站再试）：{e}")
        return

    # 真实授权接口同理：仅在平台协议允许范围内带自己的 cookie 请求接口
    # data = cf.get(api, impersonate="chrome", cookies=my_cookie, timeout=10).json()


if __name__ == "__main__":
    main()
