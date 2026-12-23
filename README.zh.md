# SecretGator

> **把日志里的密钥、IP、密码在本地换成占位符，再由你决定要不要把这份安全文本交给大模型。**

SecretGator 是一款**本地优先**的桌面端敏感数据脱敏工具。你把报错日志粘进来，它在你的电脑上
（不联网、不上传）用正则 + 词典规则把 API Key、内网 IP、邮箱、手机号、身份证、数据库连接串、
人名/公司名/地名替换成 `<API_KEY_1>`、`<IP_ADDRESS_1>` 这类类型化占位符；确认没有遗漏后，
你才可以选择用**自己的** API Key 把这份脱敏文本发给大模型分析。

一句话立场：**你的数据，你说了算。**

[![GitHub stars](https://img.shields.io/github/stars/Wyh-4/secretgator?style=social)](https://github.com/Wyh-4/secretgator/stargazers)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![CI](https://github.com/Wyh-4/secretgator/actions/workflows/ci.yml/badge.svg)](https://github.com/Wyh-4/secretgator/actions/workflows/ci.yml)

**[⬇ 下载 Windows 安装包](https://github.com/Wyh-4/secretgator/releases/latest)** · 免安装 portable 也在 Release 里 · [English](README.md)

![SecretGator 演示：粘贴日志，敏感信息变成类型化占位符](docs/screenshots/demo.gif)


## Linux 桌面版（已在 Ubuntu 24.04 实测）

Linux 版提供 **AppImage** 和 **.deb**，v0.5.0 的 AppImage 已在一台真实的 Ubuntu 24.04 桌面虚拟机
（X11/XWayland）上验证：窗口正常加载、本地后端启动、脱敏功能可用。

- 首次启动先选择界面语言（**简体中文 / English**），之后可在 **设置 → 界面语言** 中随时切换。
- 用内置示例脱敏：**12 项 / ~9 ms**，输出类型化占位符（`<API_KEY_1>`、`<JWT_1>`、`<EMAIL_1>` 等）。

![首次启动的语言选择](docs/screenshots/linux-language-chooser.png)
![英文界面的脱敏结果](docs/screenshots/linux-en-redaction.png)
![设置中的界面语言切换](docs/screenshots/linux-settings-language.png)

Linux 使用提示：

- 支持 Ubuntu 20.04+ / Debian 11+（后端按 glibc 2.31 构建，并在 Ubuntu 20.04 与 Debian 11 容器中做过冒烟测试）。
- 如果系统没装 FUSE 2（例如全新 Ubuntu 24.04 桌面），用
  `./SecretGator-0.5.0-x86_64.AppImage --appimage-extract-and-run` 运行，或安装 `libfuse2t64`。

## 自托管网关（服务器中间件）

给小团队用的独立部署形态，不需要桌面端：任何 OpenAI 兼容客户端把 `base_url` 指向
`http://你的服务器:8766/v1`，请求在**你的服务器上先本地脱敏**再转发给模型供应商，
敏感数据不出公司内网。网关密钥、IP 白名单、限速、审计日志（只记类型与数量，不记原始值）
都在一个 `.env` 文件里配置：

```bash
cp .env.example .env && docker compose up -d --build
```

部署、接线与"出站白名单强制经过"加固见 [`docs/GATEWAY.md`](docs/GATEWAY.md)。


## 原理与自证（为什么可以放心）

- **正则先跑**：固定格式的密钥在软隐私扫描之前就被摘掉，明文 Key 不会进入后续环节。
- **校验器控误杀**：IPv4 段值/版本号上下文、身份证加权校验位、银行卡 Luhn，随机数字过不了。
- **零下载软隐私**：人名/机构/地名来自随包分发的词表 + 线索规则，运行时不联网、不拉模型。
- **同值同号**：`<IP_ADDRESS_1>` 全文指同一台机器，每类独立号段，模型仍能读懂上下文。
- **两阶段闸门**：`/api/redact` 无网络调用；`/api/analyze` 只收脱敏文本，服务端二次扫描，命中即 400。
- **本地加固**：只监听 127.0.0.1 + 一次性 token + DPAPI 存 Key + 不记录请求内容。

完整的代码级说明、五分钟自证命令、以及**它不防什么**的诚实清单：[`docs/HOW-IT-WORKS.zh.md`](docs/HOW-IT-WORKS.zh.md)（[English](docs/HOW-IT-WORKS.md)）。

---

## 0.2.0 新功能：粘贴图片识别（OCR）

在左侧直接 `Ctrl+V` 粘贴截图（或把图片拖进去），SecretGator 会做**本地 OCR**：

- 引擎：RapidOCR / PP-OCRv4，模型随安装包分发，**不联网、不下载模型**
- 预处理：深色截图自动反色、放大到 1600px、灰度化（对深色终端截图很关键）
- 结果：作为**可编辑初稿**填入左侧，并显示醒目的"请核对"提示条

**关于准确率的实话**：OCR 不存在 100%。在干净白底文字上我们实测接近全对（`数据库`、`版本` 都能正确识别），
但仍可能出现 `l`/`I` 这类混淆。所以它只产出"初稿"，由你核对后再生效——**人审这一步才是真正的 100%**。
提示条里会显示引擎与耗时。

另外：启动时会有约 **1.7 秒**的丝滑加载动画（呼吸光环 + 进度条 + 淡出），不会一闪而过直接进界面。

## 中国大陆访问镜像

如果 `github.com` 打不开或很慢：

- **文档**：[README.zh.md](https://cdn.jsdelivr.net/gh/Wyh-4/secretgator@main/README.zh.md) ·
  [原理说明](https://cdn.jsdelivr.net/gh/Wyh-4/secretgator@main/docs/HOW-IT-WORKS.zh.md)（jsDelivr）
- **落地页**：<https://wyh-4.github.io/secretgator/>
- **安装包**（v0.5.0，ghproxy 镜像；失效就换 `gh-proxy.com`）：
  - Windows：[安装版](https://ghproxy.net/https://github.com/Wyh-4/secretgator/releases/download/v0.5.0/SecretGator.Setup.0.5.0.exe) · [portable](https://ghproxy.net/https://github.com/Wyh-4/secretgator/releases/download/v0.5.0/SecretGator-0.5.0-portable.exe)
  - Linux：[AppImage](https://ghproxy.net/https://github.com/Wyh-4/secretgator/releases/download/v0.5.0/SecretGator-0.5.0-x86_64.AppImage) · [.deb](https://ghproxy.net/https://github.com/Wyh-4/secretgator/releases/download/v0.5.0/SecretGator-0.5.0-amd64.deb)
  - macOS（Apple Silicon）：[dmg](https://ghproxy.net/https://github.com/Wyh-4/secretgator/releases/download/v0.5.0/SecretGator-0.5.0-arm64.dmg) · [zip](https://ghproxy.net/https://github.com/Wyh-4/secretgator/releases/download/v0.5.0/SecretGator-0.5.0-arm64.zip)
- **仓库信息（匿名 API）**：<https://api.github.com/repos/Wyh-4/secretgator>

## 核心特性

| 特性 | 说明 |
|---|---|
| **断网可用** | 脱敏引擎 100% 本地运行：PyInstaller 打包的 Python 内核 + 随包分发的词表，运行时零下载。拔掉网线，`/api/redact` 和界面脱敏照常工作。 |
| **零环境门槛** | 交付形态是 Windows 安装包（NSIS）或免安装单文件（portable），双击即用。用户不需要装 Python、Node.js、Docker，也看不到任何黑色控制台窗口。 |
| **BYOK（Bring Your Own Key）** | 不代管额度、不限制供应商。Base URL / Model / API Key 由用户自己填，兼容任意 OpenAI 兼容接口；密钥用 Windows DPAPI 加密存本地。 |
| **物理隔离的两阶段** | 脱敏与分析是两个独立接口：`/api/redact` 只收原文、`/api/analyze` 只收脱敏文本。分析按钮在脱敏完成前禁用，服务端还会二次扫描强格式密钥，命中直接 400 拒发。 |
| **文件上传** | 支持 **PDF / Word (.docx) / TXT / Markdown**：本地提取文字（扫描版 PDF 逐页 OCR），填入左侧核对后再脱敏。 |
| **可见、可核对** | 每个替换项返回 `entities` / `spans`，前端据此精确高亮；同一实体全文复用同一个编号（`<IP_ADDRESS_1>` 始终指同一台机器），映射表可逐条还原。 |
| **安全默认** | 后端只监听 `127.0.0.1` 随机端口，一次性 64 位令牌随进程生灭；令牌只经 Electron IPC 交给渲染进程，绝不写入日志或错误弹窗。 |

---

## ASCII 架构图

```
┌──────────────────────────────────────────────────────────────────────────┐
│ Electron 主进程  electron/main.js                                        │
│  单实例锁 · 无边框窗口(frame:false) · 静默拉起后端 · 退出时 taskkill /T /F  │
│                                                                          │
│   BrowserWindow ◄── contextBridge ◄── electron/preload.js                │
│        │  window.secretgator.getRuntime() → {apiBase, token, version}    │
│        │                                                                 │
│        └── child_process.spawn(python|secretgator-backend.exe, 隐藏窗口) │
└───────────────────────────────┬──────────────────────────────────────────┘
                                │ stdout 一行握手：
                                │ __SECRETGATOR_READY__ {"port":51234,"token":"…","pid":1234}
                                ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ Python 本地引擎  backend/app/  (FastAPI + uvicorn，只监听 127.0.0.1)       │
│   GET  /api/health   (免 token，供 Electron 探活)                         │
│   POST /api/redact   正则极速层 → 软隐私层(词表+线索) → 占位符映射层        │
│   POST /api/analyze  二次兜底扫描 → SSE 流式调用用户的大模型                │
│   GET/PUT /api/config  本地凭据管理（DPAPI 加密，不回传明文 key）           │
│   词表：app/redactor/data/*.txt（随包分发，运行时不下载）                   │
└───────────────────────────────┬──────────────────────────────────────────┘
                                │ 仅当用户点击"AI 智能分析"且已配置 Key
                                ▼
                    用户自己的 OpenAI 兼容大模型 API
```

三层之间的唯一通道是 `http://127.0.0.1:<随机端口>`，请求头 `X-DR-Token` 校验。
窗口关闭 → Electron 杀掉整棵子进程树 → 本地引擎退出，无孤儿进程。

---

## 目录结构

```
SecretGator/
├─ electron/                      # Electron 容器层（本仓库）
│  ├─ main.js                     # 单实例、无边框窗口、拉起后端、IPC、退出清理
│  └─ preload.js                  # contextBridge 暴露 window.secretgator
├─ frontend/                      # React + Vite + TS + Tailwind 界面
│  ├─ src/
│  └─ dist/                       # npm run build:web 产物（打包进 asar）
├─ backend/                       # Python 核心（FastAPI）
│  ├─ app/
│  │  ├─ main.py                  # 入口：token 校验 / 路由 / 握手
│  │  ├─ runtime.py               # 端口申请 / token / 握手 / runtime.json
│  │  ├─ settings.py              # 配置目录 + DPAPI 密钥存储
│  │  ├─ analyzer.py              # BYOK 流式分析 + 中文错误映射
│  │  └─ redactor/                # 正则层 / 软隐私层 / 占位符映射 / 词表 data/
│  ├─ tests/  samples/            # pytest 与回归样例
│  ├─ requirements.txt
│  ├─ secretgator-backend.spec   # PyInstaller onefile 规格
│  └─ dist/secretgator-backend.exe   # npm run build:backend 产物
├─ scripts/                       # 开发与打包脚本（Node ESM，零第三方依赖）
│  ├─ dev.mjs                     # 一键：后端 + Vite + Electron，Ctrl+C 全清理
│  ├─ backend.mjs                 # 只启动开发后端（8765）
│  ├─ build-web.mjs               # 构建前端
│  ├─ build-backend.mjs           # PyInstaller 打包后端
│  ├─ smoke.mjs                   # 后端契约冒烟测试（真实起进程 + 真实 HTTP）
│  ├─ dist-win.mjs                # 完整打包链路
│  ├─ make-icon.mjs / .py         # Pillow 生成图标
│  ├─ pyi_runtime_stdio.py        # PyInstaller 运行时钩子（noconsole 下恢复 stdout）
│  └─ _shared.mjs                 # 路径 / 子进程 / 进程树清理 / HTTP 轮询
├─ build/                         # 打包资源：icon.ico / icon.png
├─ resources/                     # extraResources 预留目录
├─ docs/
│  ├─ CONTRACT.md                 # 前后端唯一事实来源
│  └─ DEVELOPMENT.md              # 本地实测记录（命令 + 结果）
├─ dist_electron/                 # electron-builder 输出（nsis + portable）
└─ package.json                   # 根：electron、electron-builder、全部 npm scripts
```

---

## 开发运行

首次启动时可选择简体中文或 English。之后可在设置中的「界面语言」随时切换，选择会保存在本机。

### 0. 环境

- Windows 10/11 x64
- Node.js ≥ 20（实测 v24.16.0，npm 11.13.0）
- Python 3.13 + 仓库内虚拟环境 `backend/.venv`

### 1. 安装依赖（一次性）

```powershell
cd E:\github.dsh\逃课通\SecretGator

# 根目录：Electron + electron-builder（会下载约 100MB 的 Electron 二进制）
npm install

# 前端依赖
npm --prefix frontend install

# 后端依赖（若 backend/.venv 尚未创建）
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
# 打包与图标工具（仅开发/打包需要）
backend\.venv\Scripts\python.exe -m pip install pyinstaller pillow
```

### 2. 一条命令启动开发环境

```powershell
npm run dev
```

`scripts/dev.mjs` 会依次：

1. 用 `backend\.venv\Scripts\python.exe -m app.main --dev --config-dir %TEMP%\secretgator-dev-config`
   拉起后端（固定端口 **8765**，dev token `dev-local-token`；若 8765 已被健康后端占用则直接复用）；
2. 用 `npm --prefix frontend run dev` 拉起 Vite（**http://localhost:5173**）；
3. 轮询 5173 就绪后启动 Electron；Electron 主进程再次探活 8765，**复用**这个后端后显示窗口；
4. 按 **Ctrl+C** 或在界面关闭窗口时，按 Electron → Vite → 后端的顺序用 `taskkill /PID <pid> /T /F`
   杀掉整棵进程树（macOS/Linux 用 SIGTERM → SIGKILL）。

也可以拆开跑：

```powershell
npm run backend     # 只起后端 8765（可用浏览器/curl 直接调接口）
npm run web         # 只起 Vite 5173（浏览器打开时前端会回退到 dev API + dev token）
npm start           # 只起 Electron（它会自己 spawn 后端）
```

开发模式下的目录约定：

| 用途 | 路径 |
|---|---|
| 后端配置（dev） | `%TEMP%\secretgator-dev-config\config.json` |
| 运行时信息 | `<config-dir>\runtime.json`（含 port/pid，不含 token） |
| Electron 用户数据 | `%APPDATA%\SecretGator`（与生产一致） |
| 后端 stderr 日志 | `%APPDATA%\SecretGator\backend.log`（带时间戳） |
| Vite dev server | `http://localhost:5173` |
| 后端 dev API | `http://127.0.0.1:8765`，token `dev-local-token` |

### 3. 冒烟测试（后端契约）

```powershell
npm run smoke
```

真实拉起 `backend/.venv/Scripts/python.exe -m app.main --dev --config-dir <临时目录>`，
解析握手 → 校验 `/api/health`、带/不带 token 的 `/api/redact`、`/api/analyze` 兜底 400，
最后杀掉进程树并断言其退出。退出码 0/1，可直接接 CI。

### 4. 前端构建 / 后端打包

```powershell
npm run build:web       # tsc --noEmit && vite build → frontend/dist
npm run build:backend   # PyInstaller onefile → backend/dist/secretgator-backend.exe
npm run icon            # 重新生成 build/icon.ico + icon.png（默认图标）

# 换成自己的图标（png/jpg 均可，建议 ≥256x256 正方形）
backend\.venv\Scripts\python.exe scripts\make-icon-from-image.py "D:\你的图.png"
npm run build:backend && npx electron-builder --win   # 重新打包后图标生效（快捷方式图标跟随 exe）
```

---

## 断网验证步骤（核心卖点，可复现）

```powershell
# 1. 先确认后端在跑（npm run dev 或 npm run backend）
# 2. 断网：拔掉网线 / 禁用"以太网 + WLAN"网卡，或用防火墙阻断
# 3. 直接调用本地脱敏接口（token 用 dev 固定值）
curl.exe -s -X POST http://127.0.0.1:8765/api/redact ^
  -H "Content-Type: application/json" ^
  -H "X-DR-Token: dev-local-token" ^
  -d "{\"text\":\"db=postgresql://root:p@ss@10.0.0.12:5432/prod key=sk-proj-abcdefghijklmnopqrstuvwxyz0123456789 ip=192.168.1.10\"}"

# 期望：HTTP 200，返回 <CONNECTION_STRING_1> / <API_KEY_1> / <IP_ADDRESS_1>，
#       原文中的连接串密码、sk- key、内网 IP 全部消失。
```

界面上同样验证：

1. 断网后打开应用，状态灯仍为绿色"本地引擎就绪 · 离线可用"；
2. 粘贴含密钥的日志 → 点击"脱敏" → 正常返回占位符结果并高亮；
3. 此时点击"AI 智能分析"，应得到**中文**提示（`NETWORK_OFFLINE` 或 `CONFIG_MISSING`），
   而不是卡死或抛出原始异常堆栈——脱敏链路不受影响，这是设计目标。

---

## 接口速查表

后端只监听 `127.0.0.1`，端口随机（dev 固定 8765）。除 `/api/health` 外，
**所有接口都要求请求头 `X-DR-Token: <token>`**（或 `Authorization: Bearer <token>`），
否则 `401 {"detail":"缺少或无效的本地令牌"}`。完整字段见 `docs/CONTRACT.md` §2。

| 方法 | 路径 | Token | 联网 | 入参 | 出参 / 说明 |
|---|---|---|---|---|---|
| GET | `/api/health` | 否 | 否 | — | `{status:"ok", version, mode, ner, encryption, max_text_length}` |
| POST | `/api/redact` | 是 | 否 | `{text, options?:{enable_ner}}` | `{redacted_text, entities[], spans[], stats}`；`text` 1..200000，超长 `413` |
| POST | `/api/ocr` | 是 | 否 | `{image: dataURL}` | `{text, lines, engine, elapsed_ms}`，本地 OCR 初稿 |
| POST | `/api/analyze` | 是 | 是 | `{redacted_text, instruction?, api_key?}` | `text/event-stream`，事件 `start/delta/done/error`；含未脱敏密钥 → `400` |
| GET | `/api/config` | 是 | 否 | — | `{base_url, model, has_api_key, key_hint, key_source, encrypted}`（绝不返回明文 key） |
| PUT | `/api/config` | 是 | 否 | `{base_url?, model?, api_key?, clear_api_key?}` | 同 `GET /api/config` |
| POST | `/api/config/test` | 是 | 是 | `{base_url?, model?, api_key?}` | `{ok, message, latency_ms}`，失败为中文 message |

占位符格式统一为 `<TYPE_N>`（`N` 按类型独立从 1 递增，同一原文复用同一编号）：
`API_KEY` / `PRIVATE_KEY` / `JWT` / `IP_ADDRESS` / `EMAIL` / `PHONE_NUMBER` / `ID_CARD` /
`BANK_CARD` / `CONNECTION_STRING` / `MAC_ADDRESS` / `INTERNAL_HOST` / `WECHAT` / `QQ` /
`BIRTH_DATE` / `AGE` / `CERTIFICATE` / `STUDENT_ID` / `PERSON` / `ORGANIZATION` /
`LOCATION` / `MAJOR`。

Electron 侧 IPC（`window.secretgator`）：

| API | 返回 | 说明 |
|---|---|---|
| `getRuntime()` | `{apiBase, token, version, dev}` \| `null` | 后端未就绪时为 `null` |
| `window.minimize()` / `maximize()` / `close()` | `boolean` | 自绘标题栏的窗口控制 |
| `window.isMaximized()` | `boolean` | 当前最大化状态 |
| `window.onMaximizeChange(cb)` | `() => void` | 订阅最大化变化，返回取消订阅函数 |
| `versions` | `{electron, chrome}` | 版本信息 |

---

## 打包步骤

```powershell
# 一条命令：构建前端 → 打包后端 → electron-builder --win
npm run dist:win
```

它等价于依次执行：

```powershell
npm run build:web        # frontend/dist/index.html
npm run build:backend    # backend/dist/secretgator-backend.exe（PyInstaller onefile）
npx electron-builder --win --publish never
```

产物在 `dist_electron/`：

- `SecretGator Setup <version>.exe` —— NSIS 安装包（可选安装目录）；
- `SecretGator-<version>-portable.exe` —— 免安装单文件。

打包配置（`package.json` 的 `build` 字段）：`appId=com.secretgator.app`、
`productName=SecretGator`、`directories.output=dist_electron`、
`files=[electron/**, frontend/dist/**, package.json]`、
`extraResources=[backend/dist/secretgator-backend.exe → secretgator-backend.exe]`、
`win.target=[nsis, portable]`、`win.icon=build/icon.ico`、`nsis.oneClick=false`。

运行时 Electron 用 `process.resourcesPath\secretgator-backend.exe` 定位后端，
用 `app.getPath('userData')`（`%APPDATA%\SecretGator`）作为 `--config-dir`；
生产模式永远不传 `--dev`（随机端口 + 64 位一次性 token）。

---

## 体积与启动耗时

| 指标 | 实测 | 说明 |
|---|---|---|
| NSIS 安装包体积 | **98.7 MB** | 契约目标 < 120MB，达标 |
| portable 单文件体积 | **98.5 MB** | |
| 后端 exe 体积 | **21.0 MB** | PyInstaller onefile（含 Python 运行时） |
| 后端冷启动（exe → 握手） | **≈ 1.0 s** | 生产模式，含 PyInstaller 解包 |
| Electron 窗口显示 | **≈ 2.3 s** | 双击 → 窗口可见 |
| 单次脱敏耗时 | **2–8 ms** | 678 字符样例 2 ms；7,036 字符简历 8 ms |
| 测试规模 | **75 项 pytest + 13 项 smoke** | 全绿 |

> 实测命令与原始输出记录在 [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md)。
> ⚠️ 本机环境限制：**从 `E:\github.dsh` 目录树启动的 exe 会被安全策略拦下**（Electron/安装器均秒退），
> 所以构建与运行要在该目录之外进行（本次用 `F:\drbuild` 暂存打包）；安装包装到
> `%LOCALAPPDATA%\Programs\SecretGator` 后一切正常。详见 DEVELOPMENT.md §7。

---

## 安全说明

1. **只监听环回**：`127.0.0.1` + 系统随机空闲端口（dev 固定 8765），不对外网开放，不做端口转发。
2. **一次性 token**：每次启动 `secrets.token_hex(32)` 生成，随进程生灭；除 `GET /api/health`
   外所有接口校验 `X-DR-Token`（也接受 `Authorization: Bearer`）。token 只通过 IPC `runtime:get`
   交给渲染进程，**绝不写入日志、绝不出现在错误弹窗里**；握手行本身不落盘。
3. **密钥加密存储**：Windows 用 DPAPI（`ctypes` 调 `CryptProtectData`）加密后 base64 存入
   `%APPDATA%\SecretGator\config.json` 的 `api_key_enc`；`GET /api/config` 只返回
   `has_api_key` 与 `key_hint`（如 `sk-…c3f1`）。无 DPAPI 的环境降级为明文并在返回体标记
   `encrypted:false`，界面会提示风险。
4. **不记录敏感数据**：后端 `access_log=False`，日志不记录请求行；Electron 只把后端 stderr
   追加进 `backend.log`（带时间戳、2MB 轮转），写入前还会把 token 打码。
5. **物理隔离两阶段**：`/api/analyze` 只接受 `redacted_text`，服务端再用 `find_strong_secrets`
   扫一遍强格式密钥/连接串/身份证等，命中即 `400` 拒发；即使没有配置 API Key，也是 400 而不是 500。
6. **Electron 加固**：`contextIsolation:true`、`nodeIntegration:false`、`sandbox:true`、
   不启用 remote 模块；`will-navigate` 拦截离开应用的导航；`setWindowOpenHandler` 一律 deny
   （仅 `https:` 交给系统浏览器）；权限请求全部拒绝；渲染进程看不到 `ipcRenderer` 原始对象。
7. **无遥测、无中转**：项目不自建任何中转服务，脱敏结果与映射表始终留在本机内存/本机配置目录。

---

## 已知盲区 —— 帮我们补上"还没想清楚"的秘密格式

SecretGator 目前内置 **21 类实体**并带校验器（见上表），但真实日志里总会出现还没人写过规则的格式：
厂商私有 token、内部 ID、签名 URL、硬件标识、租户密钥、"密码就是下一个字段"这类约定。我们不想
凭感觉瞎写正则——写错的代价是要么漏掉密钥，要么把半篇日志都涂黑。

**如果你见过这类值（把真实内容换成假值），欢迎开 issue，附上：**

1. **形状**：例如 `acme_sk_[A-Za-z0-9]{32}`、`X-Tenant-Secret: <uuid>`
2. **出现位置**：日志行 / 配置键 / 请求头 / 简历字段
3. **脱敏后的示例**，最好再加一个**不该被脱敏**的反例
4. 能否用前缀/校验位/固定长度验证（`sk-` 前缀、base64 填充等）

我们会把规则加进 `backend/app/redactor/regex_layer.py`，能校验的加进 `validators.py`，并补一条回归用例到
`backend/tests/`。这是一个开放的长期任务，进度见 [#4](https://github.com/Wyh-4/secretgator/issues/4)。

## 已知限制

- **软隐私是规则 + 词典方案**：人名/机构名/地名靠姓氏表、机构后缀、地名表与线索词识别，
  不是深度学习 NER。召回率有限（生僻姓名、无后缀机构名可能漏），但误杀率低；`options.enable_ner=false`
  可只跑正则层。这是 v0.1 的明确取舍（见开发文档"风险"章节）。
- **本期仅 Windows**：打包目标是 NSIS + portable，图标为 `.ico`；macOS 需要单独的签名/公证与 `.icns`，
  不在本期范围（Electron 主进程已留出非 Windows 的 `SIGTERM` 清理分支）。
- **单段文本**：一次只能处理一段（上限 200000 字符），不做批量文件、目录扫描、数据库直连。
- **无自动更新 / 无代码签名**：首次运行 Windows SmartScreen 可能提示"未知发布者"。
- **AI 分析依赖用户自备 Key 与外网**：断网时分析功能按设计报错（中文提示），脱敏功能不受影响。
- **OCR 是初稿**：任何 OCR 引擎都无法保证 100%，识别结果需人工核对后再脱敏。
- **词表是静态资源**：随包分发，运行时不更新；新增词表需重新打包。

---

## FAQ

**Q：真的完全不联网吗？**
A：脱敏链路（`/api/redact`、正则层、软隐私层、词表）零网络调用，运行时也不下载任何模型。
只有你主动点击"AI 智能分析"且配置了 API Key 时，后端才会把**已脱敏文本**发给你指定的模型接口。

**Q：会不会把我的日志传到你们服务器？**
A：本项目没有服务器、没有中转、没有遥测。原文只在本机内存里走脱敏流水线，映射表只在本机内存中，
随响应返回给本机界面。

**Q：为什么窗口是无边框的，怎么拖动/最大化？**
A：界面自绘标题栏（`-webkit-app-region: drag`），右侧按钮通过 preload 调用
`window.secretgator.window.minimize()/maximize()/close()`。

**Q：关掉窗口后 Python 进程会不会残留？**
A：不会。`before-quit` / 窗口 `close` / `window-all-closed` 都会执行
`taskkill /PID <pid> /T /F`（Windows）杀整棵进程树；`npm run dev` 的 Ctrl+C 也会清理
Electron / Vite / 后端三个进程树。可用任务管理器搜 `secretgator-backend` 验证。

**Q：端口会冲突吗？**
A：生产模式由系统分配随机空闲端口；dev 模式优先 8765，被占用时后端自动退回随机端口并在握手行
里告知 Electron。`npm run dev` 还会复用已在 8765 上运行的健康后端，避免重复拉起。

**Q：怎么确认脱敏真的生效？**
A：跑 `npm run smoke`（13 项断言，覆盖占位符存在性、原文消失、401、400 兜底、无残留进程）；
界面右栏会高亮每个占位符，并可查看 `entities` 映射表。

**Q：双击安装包提示 Microsoft Defender SmartScreen「无法识别的应用」？**
A：安装包未做代码签名（无证书），属于预期提示。点「更多信息」→「仍要运行」即可；
如需根治，需要购买代码签名证书并配置 electron-builder 的 `win.signingHashAlgorithms` / `certificateFile`。

**Q：安装时报 "Could not create temporary directory!"？**
A：这是 NSIS 安装器的临时目录冲突，通常是同时跑了两份安装器（或上一次安装未退出）。
在任务管理器结束多余的 `SecretGator Setup *.exe` / `Un_A*.exe` 后重试即可（本次已复现并验证）。

**Q：为什么从项目目录里双击 `win-unpacked\SecretGator.exe` 会闪退？**
A：本机对 `E:\github.dsh` 这棵目录树下的可执行文件有安全策略拦截（Electron/安装器都会秒退），
与程序本身无关。请使用安装后的 `%LOCALAPPDATA%\Programs\SecretGator\SecretGator.exe`；
开发时也请把构建目录放在该路径之外，详见 `docs/DEVELOPMENT.md` §7。
**Q：为什么打包出来的 exe 这么大？**
A：单文件里含 Python 运行时、FastAPI/uvicorn/pydantic/openai 等依赖。安装包中含 Electron
（Chromium + Node），属于同类桌面应用的正常量级。

---

### 安装包实际多大？

| 系统 | 架构 | 最低版本 | 文件 | 下载大小 |
|---|---|---|---|---|
| Windows 10/11 | x64 | Windows 10 | `SecretGator.Setup.0.5.0.exe` | **258.21 MB**（270,752,348 字节） |
| Windows 10/11 | x64 | Windows 10 | `SecretGator-0.5.0-portable.exe` | **257.92 MB**（270,451,570 字节） |
| Linux | x64 | Ubuntu 20.04+ / Debian 11+ | `SecretGator-0.5.0-x86_64.AppImage` | **320.89 MB**（336,473,196 字节） |
| Linux | x64 | Ubuntu 20.04+ / Debian 11+ | `SecretGator-0.5.0-amd64.deb` | **285.29 MB**（299,145,312 字节） |
| macOS（Apple Silicon） | arm64 | macOS 11+ | `SecretGator-0.5.0-arm64.dmg` | **255.04 MB**（267,424,310 字节） |
| macOS（Apple Silicon） | arm64 | macOS 11+ | `SecretGator-0.5.0-arm64.zip` | **250.46 MB**（262,625,392 字节） |

Windows 安装后占用 ≈ **450 MB**。体积大头是后端单文件 **180.3 MB**（Python + onnxruntime + PP-OCRv4 模型 +
PyMuPDF + python-docx + lxml）；没有 OCR/PDF 支持时安装包约 99 MB（v0.1.0），v0.3.0 约 192 MB，文档支持再加约
65 MB。AppImage/deb 更大是因为 Electron 运行时近乎未压缩地打进去了。

### 密钥如何存放？

| 系统 | 配置文件 |
|---|---|
| Windows | `%APPDATA%\SecretGator\config.json` |
| macOS | `~/Library/Application Support/SecretGator/config.json` |
| Linux | `${XDG_CONFIG_HOME:-~/.config}/SecretGator/config.json` |

- Windows 走 **DPAPI**（`CryptProtectData`），存为 `api_key_enc: "dpapi:<base64>"`，绑定当前 Windows
  用户：换用户或换机器都解不开。
- 其它平台（或 DPAPI 失败时）退化为明文 `api_key`，同时 `encrypted: false`，界面红字警告；文件尽量以
  `0600` 权限写入。
- 渲染进程拿不到明文：`GET /api/config` 只返回 `has_api_key` 和 `key_hint`（如 `sk-…a1b2`），Key 不写日志。
- 读取优先级：请求临时覆盖 → 配置文件 → `SECRETGATOR_API_KEY` 环境变量；可用 `SECRETGATOR_CONFIG_DIR`
  改配置目录（portable 场景）。

### 能否对接兼容 OpenAI 的接口？

可以。后端用官方 `openai` SDK，`base_url` 可配置：

- 地址必须以 `http://` 或 `https://` 开头（尾部斜杠会被去掉），默认 `https://api.openai.com/v1`。
- 支持 OpenAI、DeepSeek、通义千问兼容模式、Moonshot、vLLM、LM Studio、OneAPI、Ollama
  （`http://localhost:11434/v1`）等，只要实现了 `POST /chat/completions` 流式接口。
- 请求参数：`stream=true`、`temperature=0.3`、`max_tokens=2048`、超时 120s；界面按 SSE 逐字渲染。
- 不支持：Anthropic 原生 `/messages`、只有 `/responses` 的接口、以及不带 deployment 路径的 Azure
  OpenAI（需 `https://<resource>.openai.azure.com/openai/deployments/<model>/`）；必要时前面挂兼容代理。
- 分析只接收**脱敏后**的文本：服务端发现残留密钥会直接 400，不会把原文发给模型。

### OCR 识别准确率如何？

不存在 100% 的 OCR。本机（i5-12450HX，RapidOCR / PP-OCRv4）实测：

- 纯白底 28px 文字：7 行全部识别，仅 1 个字符错（`API_KEY` → `APl_KEY`）；`数据库`、`版本`、手机号、
  邮箱、连接串、经纬度均正确。
- 深色主题截图（1360×880，即本应用界面）：62 行，正文基本正确，但小字/低对比度会出错
  （`v0.1.0` → `ve.1.0`）；所以深色图会先反色再放大到 1600px。
- 速度：首次约 9.5s（含模型初始化），热启动约 5s；与 CPU、图片大小有关。Windows 自带 OCR 兜底约 1.4s，
  但准确率更低（`数据库` → `数扌居库`），所以默认用 RapidOCR。
- 结果是**可编辑初稿**，并提示"请核对后再脱敏"；真正的"正确"来自人工核对这一步，而不是引擎承诺。

### DPAPI 不可用时表现如何？

- Linux/macOS 上 `dpapi_available()` 为 false；Windows 上若 `CryptProtectData` 失败（如受限服务账户）也为 false。
- 不会拒绝保存：退化为明文写入 `config.json` 的 `api_key` 字段（无 `api_key_enc`），功能不受影响，
  接口返回 `encrypted: false` / `dpapi_available: false`。
- 设置页会显示红字：*"当前系统未启用加密存储，API Key 将以明文保存在本机配置文件中。请限制此电脑的
  访问权限，避免密钥泄露。"*，状态为 **未启用（明文存储）**。
- 此时安全边界靠文件权限（`0600`）+ 全盘加密（BitLocker / FileVault / LUKS）。回到 Windows 后重新保存
  Key 会再次用 DPAPI 加密。
- 若配置里的 `dpapi:…` 解不开（换了用户/机器），按"没有 Key"处理并提示重新输入，不会崩溃或误用旧 Key。

### 支持上传哪些文件？

`PDF`、`Word (.docx)`、`TXT`、`Markdown`，通过「上传文件」按钮或直接拖入左侧面板。

- 解析完全本地（`POST /api/extract`），文字作为可编辑初稿填入左侧，核对后再生效。
- **扫描版 PDF**：没有文字层的页面按 200 DPI 渲染后走本地 OCR，**每个文件最多 OCR 10 页**，提示条会说明走了几页。
- 限制：单文件 **20 MB**、提取文本 **200,000 字符**；超出会明确报错，不会静默截断。
- 不支持：旧版 `.doc`（请另存为 `.docx`）、加密/带口令的 PDF、其它格式（图片请走粘贴 OCR）。

## 相关文档

- [`docs/CONTRACT.md`](docs/CONTRACT.md) —— 前后端唯一事实来源（运行模型、HTTP 接口、脱敏流水线、验收清单）
- [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md) —— 本地实测命令与结果（后端启动、smoke、前端构建、打包）
- [`docs/requirements-v0.1.md`](docs/requirements-v0.1.md) —— 产品需求背景（原始需求文档）
