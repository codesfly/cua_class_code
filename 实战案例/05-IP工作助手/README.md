# 自媒体 IP 工作助手 · 6 周贯穿项目

本项目把第 1 周的选题接入桌面、浏览器、Agent、审批、部署和评测。所有默认页面和数据都是本地课程样例，不连接真实账号。固定响应/回放、真实 HTTP 协议、真实浏览器、原生桌面与真实云模型分别标明验证范围。

## 学员目录与安装

宿主进入第 1 周建立的学员目录，`MATERIALS` 指向下载的完整课程资料根目录。只在首次复制项目时执行：

```bash
cd "$HOME/cua-camp"
MATERIALS="/请替换为课程资料实际绝对路径"
cp -R "$MATERIALS/实战案例/05-IP工作助手" lessons/ip_assistant
.venv/bin/python -m pip install -r lessons/ip_assistant/requirements.txt
.venv/bin/python -m playwright install chromium
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run init --topic outputs/topic.md
```

复制前检查目标目录不存在，避免嵌套或覆盖学员修改。若尚未做 W3，可用 `init` 不带 `--topic` 创建明确标注的课程模拟任务；正式跨周验收要接自己的 W3 输出。初始化后的 ID 来自选题文件，本例为 T-P001。不要靠修改输出 JSON 假装通过。

此后重开终端先回学员目录。宿主脚本使用 `.venv/bin/python`；容器桌面脚本使用 `/usr/bin/python3`（GTK/AT-SPI 系统包）或 `/config/cua-venv/bin/python`（PyAutoGUI）。桌面练习要从容器浏览器终端运行，不操作宿主。

## 文件与阶段

| 文件 | 周次与作用 |
|---|---|
| desktop_lab.py / desktop_coordinates.py | W4 原生练习窗口、坐标操作与结果校验 |
| desktop_probe.py | W5 真实 AT-SPI 元素定位、状态与回读 |
| browser.py | W6 浏览器读写；W10 界面执行；W12 截图模板回退 |
| web_fixed.py | W6 无规划器的固定浏览器基线流程，与 W10 Agent 共用 `LabBrowser` 执行器 |
| runtime_contract.py | 单实例证据所有权与真实保存回读/清理异常契约，供 `project.py`、`browser.py`、`evaluate.py` 共用 |
| network_lab.py | W7 本机 HTTP：正常、空数据、过期、拒绝、临时限流与坏 JSON |
| bridge.py | W8 真实桌面回执 → 本地浏览器表单 → 回读 |
| project.py | 数据交接、工作流、模型协议、Agent、SQLite 审批与迁移 |
| graph_review.py | W11 LangGraph + SQLite 的跨进程审批 |
| creator_draft_box.py | W11+ 半自动创作者草稿箱桥接：合规红线门禁 + SQLite 审批校验 + 仅存草稿不点发布 |
| recording_board.py | W1 第 07 节：把查证卡 + 零 AI 味口播稿转为 16:9 横屏精选（兼容 9:16）动态画板、S 键提词器与安全区审计回执 |
| Dockerfile | W13 无界面任务的最小部署，桌面执行器另运行 |
| evaluate.py | W15 固定流程与回放策略的同任务评测，不是云模型成绩 |
| verify_assistant.py | 线 B 查证助手：检索标准 → 定位条款 → 截图 → 对照配料表 → 组装查证卡 |
| evidence_card.py / gb_whitelist.json | 查证卡格式、标准号白名单；草稿箱门禁、查证助手与判分共用 |
| verify_project.py / verify_desktop.py | 讲师和维护者的集成验收，学员作业另有自主修改 |

## W4–W5 原生桌面

先在宿主复制项目到学员 `lessons/ip_assistant`，W1 Compose 的 `/lessons` 只读挂载会看见它。启动沙箱，进入沙箱桌面终端：

```bash
sudo apt-get update
sudo apt-get install -y python3-tk python3-venv scrot python3-gi python3-pyatspi gir1.2-gtk-3.0 xdotool dbus-x11
test -f /config/.Xauthority || touch /config/.Xauthority
test -x /config/cua-venv/bin/python || python3 -m venv /config/cua-venv
/config/cua-venv/bin/python -m pip install -q pyautogui==0.9.54
dbus-run-session -- bash
export NO_AT_BRIDGE=0
export GTK_MODULES=gail:atk-bridge
# 在下一行输入宿主 outputs/ip-run/run.json 中的 run_id
read -r RUN_ID
/usr/bin/python3 /lessons/ip_assistant/desktop_lab.py --output /work/w04-native.json --run-id "$RUN_ID" &
```

在宿主打开 `outputs/ip-run/run.json`，复制本次唯一 `run_id`。上面 `read` 那一步粘贴该值后回车；窗口命令已带上变量。未绑定的单独桌面练习可以运行，但 W8 不接受它作交接。

保持在这个 DBus shell 中执行后续命令。新窗口标题为 `CUA IP Native Lab`。W4 将鼠标分别放到输入框和 Verify 按钮，用下面命令读取当前坐标，每次有 5 秒移动时间：

```bash
/config/cua-venv/bin/python -c 'import time, pyautogui; time.sleep(5); print(pyautogui.position())'
```

记下两组实际数值，替换下面的数字。示例数字不是所有环境的保证值。按回车后有 3 秒切回课程窗口；脚本先检查唯一课程窗口、活动窗口和坐标边界。

```bash
/config/cua-venv/bin/python /lessons/ip_assistant/desktop_coordinates.py --x 150 --y 185 --button-x 160 --button-y 270 --receipt /work/w04-native.json
```

成功需产生 `status=verified, actual=T-P001` 的真实回执。若错误焦点/坐标触发 mismatch 或没有回执，关掉本次窗口，用新回执名重开，重新测量。不能编辑回执使其通过。窗口移动后旧坐标可能失效，W5 用元素路径解决。

W5 关闭旧窗口，另开一个新回执的练习窗，在同一 DBus shell 执行：

```bash
/usr/bin/python3 /lessons/ip_assistant/desktop_lab.py --output /work/w05-native.json --run-id "$RUN_ID" &
/usr/bin/python3 /lessons/ip_assistant/desktop_probe.py
```

等窗口出现后再运行 probe。预期 `via=AT-SPI, status=verified`。移动窗口后用新回执重试，仍可定位。分别用 `--disabled` 和 `--duplicate` 启动练习窗，probe 应退出 1，不能产生通过回执。结束时关闭课程窗口，`exit` 离开本次 DBus shell。

GTK 是本课的隔离 Linux 实现；原生 macOS AX、Windows UIA 的原底稿保留参考，不能把本实验叫成原生三系统全部实测。

## W6–W8 浏览器、接口与交接

浏览器依赖装在宿主 `.venv`，课件页面由 `browser.py` 在内存创建，外部请求被拦截。默认 Playwright 使用已安装的 Chromium；本次容器验收使用系统 Chromium，并设置 `CUA_CHROMIUM=/usr/bin/chromium`，两种环境分别记录。

```bash
.venv/bin/python lessons/ip_assistant/network_lab.py --case normal
.venv/bin/python lessons/ip_assistant/network_lab.py --case retry
.venv/bin/python lessons/ip_assistant/network_lab.py --case expired
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run workflow --fail-at draft
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run workflow
.venv/bin/python lessons/ip_assistant/bridge.py --workdir outputs/ip-run --desktop private/lab/w05-native.json
```

正常取一条模拟指标；临时限流第二次成功；过期会话退出 1。工作流故障先完成 brief，下一次跳过已完成阶段；内容变化时要求新运行。桥接只有桌面回执的唯一 run_id、任务 ID 与当前任务一致且真实 verified 才进入浏览器。`bridge-result.json` 为本地模拟完成，不是平台发布。

这里的 brief/draft/package 是最小交接链。配音、字幕、封面和渲染属于可替换工具包；需要内容成片时可参考原 12 周媒体与流水线工具包（见 Git 历史 `9dc3838`）接入，旧工具各自版本和真实平台验收范围不自动转移。核心课不要求每人购买配音服务。

### 换一个选题继续交接

W8 自主修改时，以 W3 导出的另一个选题文件初始化新的目录，例如 `outputs/ip-run-2`。从新目录的 `item.json`、`run.json` 分别取得选题 ID 和 run_id；不能沿用 T-P001 或上次 run_id。关闭旧练习窗，在同一 DBus shell 内执行：

```bash
read -r TOPIC_ID
read -r RUN_ID
/usr/bin/python3 /lessons/ip_assistant/desktop_lab.py --output /work/w08-second-native.json --topic-id "$TOPIC_ID" --run-id "$RUN_ID" &
```

等新窗口出现后，运行元素脚本：

```bash
/usr/bin/python3 /lessons/ip_assistant/desktop_probe.py --text "$TOPIC_ID"
```

宿主针对新目录运行 `bridge.py --workdir outputs/ip-run-2 --desktop private/lab/w08-second-native.json`。桌面窗口和脚本两端都需使用相同新 ID；W4 的坐标执行器对应参数是 `--text`。这是换业务输入，不能编辑回执伪造通过。

W8 的故障演示需在尚未完成 workflow 的运行目录进行；已完成的步骤会正确跳过，不能把这种跳过误判为故障注入失效。重录时用新运行目录并重新生成绑定回执。

## W9–W10 模型与循环

```bash
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent --scenario forbidden
```

默认 `replay` 策略是真实浏览器上的确定性规划替身，依次填草稿、保存本地、验证完成。禁止工具退出 1。`agent-result.json` 标注 planner；没有调用模型就不能写“真实 AI 操作”。

真实模型入口从环境读取 Key，不在命令参数或课程仓库中填凭据：

```bash
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent --planner http --endpoint https://api.deepseek.com/chat/completions --model deepseek-flash
```

运行前在本人环境准备 `CUA_MODEL_KEY`，模型 ID 以账户当前可用列表为准。该入口使用 Chat Completions 工具调用；宿主再次验证工具名、参数、任务身份与结果。默认课堂让模型读结构化文本观察，不据此宣称服务商只能处理文本。截图定位通过独立适配器处理；本地 HTTP 夹具仅用于协议测试，不等同于云模型验收。

## W11 审批与跨进程恢复

先完成 workflow 生成 package；第一条命令打印待审批的 hash：

```bash
.venv/bin/python lessons/ip_assistant/graph_review.py --workdir outputs/ip-run --task REVIEW-01
```

核对任务和内容，在新终端回到学员目录，将打印的 hash 填入下一条命令：

```bash
.venv/bin/python lessons/ip_assistant/graph_review.py --workdir outputs/ip-run --task REVIEW-01 --decision approve --hash 本次输出的完整hash
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run status
```

预期审批 approved，收据仅写本地 SQLite。用另一个 task 练 reject；错 hash、内容已改、未知 task 和完成后重复恢复都应停止。`interrupt` 节点不做副作用，下游执行；本地收据与决定同一事务写入。外部平台不共享这个事务，需要平台幂等键或查询补偿，不能据此保证外部“恰好一次”。

通过审批后，可用半自动草稿箱桥接把已核对稿件写入草稿箱并严格停在人工点「发布」之前（代码层面物理拦截任何发布按钮选择器）：

```bash
# 1) 本地离线创作者草稿箱仿真验证（不访问外网）
.venv/bin/python lessons/ip_assistant/creator_draft_box.py --workdir outputs/ip-run --task REVIEW-01 --mode local-preview
# 2) 真实账号跟练（需本机在 persistent-profile 中自行扫码登录，并先确保 package.json 含白名单国标号且已 approve）
#    抖音视频发布页须先传 --video-file 才会挂载标题框与「暂存离开」按钮；--saved-selector 指向暂存成功提示，避免误匹配左侧栏“草稿箱”
.venv/bin/python lessons/ip_assistant/creator_draft_box.py --workdir outputs/ip-run --task REVIEW-01 --mode persistent-profile --profile-dir "$HOME/.cua-creator-profile" --creator-url https://creator.douyin.com/creator-micro/content/post/video --video-file outputs/k4-1-douyin.mp4 --save-selector 'button:has-text("暂存离开")' --saved-selector 'text=暂存成功' --require-gb --card content/week4-cards.csv --card-id K4-1 --confirm-quote 稿件指定句前6字
```

草稿箱门禁分四层：
1. **合规词**：黑名单只能兜底，一定会漏，第 4 周现场题会让你亲手绕过它。
2. **标准号白名单**：正文里出现的每个 GB 编号都必须在 [gb_whitelist.json](gb_whitelist.json) 中，编造的编号会被拦下。
3. **审批锁**：`--draft-text` 必须与已批准的 `package.json` 一致，不能另塞一段没审过的文字。
4. **真实账号门槛**：必须绑定本人查证卡（支持国标卡与跨赛道参数卡；纯工程 `BIZ:` 卡不得用于公开自媒体账号），人工抄写稿件中指定一句话的前 6 个字；读写兼容标准表单与富文本 `contenteditable` 编辑器，并强制通过 `--saved-selector` 核验保存成功状态回执。

> **边界**：这些护栏写在你自己的仓库里，防的是程序误发、批而不读、AI 编造标准号，**防不住你本人蓄意改代码**。它不是合规保障，合规责任在点下「发布」的人。

需要把每周查证卡直接拿来制作**抖音横屏精选动态画板**时，可运行 `recording_board.py` 生成 4 幕交互画板（自带合规词/白名单拦截、`16:9` 横屏精选与 `9:16` 安全区自检、`S` 键单键推进与 `P/C/G` 提词器，对应 第 1 周第 07 节）：

```bash
# 1) 零账号新手先体验内置 T-P001 酱油国标 16:9 横屏画板与安全区自检回执
.venv/bin/python lessons/ip_assistant/recording_board.py --demo --ratio 16:9 --output outputs/demo-board-16-9.html --audit-json outputs/demo-audit.json
# 2) 用本人查证卡 + 口播定稿生成真实画板（支持 GB / QB / SPEC 卡，拦截 BIZ 卡与医疗红线词）
.venv/bin/python lessons/ip_assistant/recording_board.py --card content/week1-cards.csv --card-id K1-1 --script notes/script-k1.txt --ratio 16:9 --output outputs/k1-1-board-16-9.html --audit-json outputs/k1-1-audit.json
```

## W12–W15 混合定位、部署、可靠性和评测

```bash
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent --scenario visual
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent --scenario duplicate
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent --scenario disabled
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent --scenario false-success
.venv/bin/python lessons/ip_assistant/evaluate.py --output outputs/evaluation.json
```

visual 用真实截图里的固定蓝色模板标记定位，再回读输入值。它不是 VLM 语义 grounding，也不能迁移为任意网页点击器。重复目标、禁用和“按钮没真正保存”都需停止。评测报告分别给出任务完成数、应停止场景是否正确停止、耗时与模型调用范围；回放模式不报真实模型计费。

W13 宿主构建数据任务镜像：

> **构建前必看（`.dockerignore` 教学检查点）**：`Dockerfile` 第 4 行同时复制 `project.py` 与 `runtime_contract.py`，而课程母本 `.dockerignore` 默认仅放行 `!Dockerfile` 与 `!project.py`。在学员副本执行下面 `docker build` 前，请先按第 5 周 W13 教程在 `lessons/ip_assistant/.dockerignore` 末尾补一行 `!runtime_contract.py`（不要删除首行 `*`），否则构建阶段会在 `COPY` 处报错退出。

```bash
docker build -t cua-ip-data:local lessons/ip_assistant
```

先建立一个新的专用运行目录，按 W13 教程以当前非 root 学员 UID 覆盖镜像默认 UID 65534，再仅把它挂到 `/data`。不要直接挂载整个个人目录。完整宿主挂载命令与本次实测说明见 W13 教程。镜像不包含浏览器、GUI 或模型凭据；适合本地数据工作流和审批状态。

## W16 迁移与最终自检

```bash
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/document-run init --domain documents
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/document-run workflow
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/document-run agent
.venv/bin/python lessons/ip_assistant/verify_project.py
```

迁移样例把业务任务换成 DOC001 行业资料摘要，继续复用浏览器、审批和日志。这是最小迁移起点，学员要再换自己的字段或处理规则并提供差异与运行证据，不能只运行默认样例交作业。

技术依据：[Playwright 定位](https://playwright.dev/python/docs/locators)、[工具调用协议](https://api-docs.deepseek.com/guides/tool_calls/)、[LangGraph 中断](https://docs.langchain.com/oss/python/langgraph/interrupts)。课程框架与平台实现可替换，输入、权限、状态和验证责任保持明确。

## 真实截图模型路径（已单独实测）

2026-11-07，官方 Vision 文档和账户模型列表均支持 `deepseek-flash` 图像输入。本课程仍把规划与定位分成两个职责，允许同一服务分别承担两种角色；不再使用“DeepSeek 只能读文本”的旧表述。[官方图像接口](https://api-docs.deepseek.com/guides/vision/)

已完成一次真实截图→模型返回归一化边界框→宿主校验→点击输入→回读，以及三步真实模型规划循环。截图仅包含课程模拟页面，没有真实账号材料。默认模板练习保留作为不调用模型的可复现路径。

```bash
.venv/bin/python lessons/ip_assistant/project.py --workdir outputs/ip-run agent --scenario visual --grounding model --planner http --endpoint https://api.deepseek.com/chat/completions --model deepseek-flash
```

运行前按项目 README 配置本人凭据；模型 ID、图片能力和账单以实际账户为准。`grounding.py` 拒绝低置信度、歧义、非有限数字、反向或越界边界框。有效坐标也只是候选，动作后仍需回读。此次通过不代表任意页面的定位准确率。
