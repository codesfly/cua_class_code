# W13 速查表 · 沙箱生产化：四要点 / Windows 线 / 自建 vs 上云

## 一、Linux 沙箱生产化四要点（W1 webtop → 能交付）

| 要点 | compose 写法 | 为什么 |
|---|---|---|
| **数据卷持久化** | `cua-sessions:/config/.cua-sessions` 等具名卷 | **容器可以随时删，数据不能随容器删**（会话与简报存入数据卷） |
| **资源限制** | `deploy.resources.limits: {cpus: "2.0", memory: 4g}` | 别让 Agent 跑飞吃垮宿主机 |
| **强制 X11** | `PIXELFLUX_WAYLAND=false` | W1 老朋友：Selkies 默认 Wayland，pyautogui 打不动 |
| **cron 预留** | `./crontab:/etc/cron.d/cua-assistant:ro` 挂载点 | 定时只读调度，叠加 `flock` 与 `timeout` |

补充细节（实测校准）：

- webtop 里 **桌面用户 abc 家目录=/config**：所有运行态配置、`.venv` 与会话统一存入具名卷（如 `/config/.cua-sessions`），删除重建容器后状态仍在。
- 会话卷是持久化，但**会话文件仍不进 Git**（在卷里、不在仓库）；`.env` 走环境变量。
- 镜像下载按 W1 的可验证顺序排障；Python 依赖装进虚拟环境，镜像和离线包都核摘要。
- `shm_size: "1gb"`：浏览器要够共享内存，太小 Playwright 页面会崩。

## 二、可复现的硬标准

> 给一台没装过任何东西的机器，只有 Docker：
> `git clone` → `cd` → `docker compose up -d` → 五分钟跑起来。

验证三连：

```bash
./ops.sh up      # 起容器，浏览器开 https://localhost:3001（首次点「继续前往」）
./ops.sh setup   # 首次装依赖（--break-system-packages）
./ops.sh smoke   # 假源冒烟出简报 → 删容器重建 → 简报还在（数据卷生效）
```

## 三、Windows 线：一次性 vs 持久

| | Windows Sandbox | Hyper-V 虚拟机 |
|---|---|---|
| 定位 | 轻量**一次性**（`.wsb` 双击即起） | **持久化**完整 VM |
| 关掉后 | 什么都不留（装的库也没了） | 都留着 |
| 适合 | 跑一次性任务、要干净环境 | 反复用、要装软件 |
| 前提 | Win Pro/Ent 自带 | 开 Hyper-V 功能 |

Windows 桌面自动化没有 Wayland 坑，但有 W4 讲过的 DPI 缩放和 UAC 权限。

## 四、自建 vs 上云：云沙箱四象限（2026）

| 象限 | 代表 | 适合 |
|---|---|---|
| 代码沙箱 | E2B | 只跑代码 / REPL，不需要图形桌面 |
| 浏览器云 | Browserbase（精致）/ Hyperbrowser（走量）/ Steel（开放） | 只操作网页、要托管无头浏览器、并发抓取 |
| 全桌面 | Scrapybara（Ubuntu/Windows 虚拟桌面，`act()` 直连 computer use） | 要完整桌面 + computer use，不想自建 |
| 厂商托管 | 以录制当天官方产品为准 | loop 与执行环境交给厂商，重点评估权限、数据与锁定 |

**决策框架**（判断锚：要不要完全可控、数据能不能出本地、有没有运维精力）：

| 你的处境 | 建议 |
|---|---|
| 学习 / 要完全可控 / 数据敏感不出本地 | **自建**（本课 webtop 路线） |
| 只跑代码 / 只操作浏览器、量大、不想运维 | 上云（E2B / Browserbase 等） |
| 要快速起完整桌面 Agent、能接受托管 | 全桌面云（Scrapybara 类，**用前验活**） |
| 团队产品化、要弹性伸缩 | 厂商托管 / 浏览器云 |

云服务变动快，引用前请实测可用性；别把「上云」等同于「更优方案」，小规模或教学自建通常更直接。

## 五、常见坑

- 忘了 `PIXELFLUX_WAYLAND=false` → 桌面自动化全失灵（W1 就栽过）。
- 数据写在容器层没进卷 → 删容器全没；先 `ls` 确认写的路径在挂载点下。
- 调度脚本越写越厚 → 起停/装依赖/看日志/跑一轮，够了；一个容器一个人用，别上 Kubernetes。
- Windows Sandbox 里装的库关掉就没 → 要持久用 Hyper-V。
- `deploy.resources.limits` 生效前提是 docker compose v2（用 `docker compose version` 确认）。
