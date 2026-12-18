# SecretGator 工程契约 v0.1（前后端唯一事实来源）

> 本文件是 UI 层、Electron 容器层、Python 核心层三方的对接契约。任何实现偏离本文件即为 bug。
> 需求来源：`F:\SecretGator 项目开发文档 v0.1.md`。

## 0. 目录布局

```
F:\SecretGator\
├─ backend/                 # Python 核心（FastAPI + 脱敏流水线），独立可验收
│  ├─ app/
│  │  ├─ main.py            # FastAPI 入口 + token 校验 + 静态托管（可选）
│  │  ├─ runtime.py         # 端口申请 / token 生成 / 握手输出 / 信号处理
│  │  ├─ settings.py        # 配置与密钥存储（DPAPI 加密，不落日志）
│  │  ├─ schemas.py         # Pydantic 入参出参
│  │  ├─ analyzer.py        # BYOK OpenAI 兼容流式分析 + 中文错误映射
│  │  └─ redactor/          # 脱敏流水线
│  │     ├─ types.py        # 实体类型与占位符定义
│  │     ├─ validators.py   # 校验器（IP / 身份证校验位 / Luhn / 密钥前缀）
│  │     ├─ regex_layer.py  # 正则极速层
│  │     ├─ ner_layer.py    # 软隐私层（词典 + 线索 + 后缀规则，零运行时下载）
│  │     ├─ placeholder.py  # 一致性映射 + 重叠消解 + 替换
│  │     ├─ data/           # 随包分发的词表（姓氏、省市、机构后缀、英文名）
│  │     └─ pipeline.py     # 流水线编排（正则 → NER → 映射）
│  ├─ tests/                # pytest
│  ├─ samples/              # 真实日志回归样例集
│  └─ requirements.txt
├─ frontend/                # React + Vite + TS + Tailwind（Shadcn 风格组件）
├─ electron/                # main.js / preload.js
├─ scripts/                 # dev.mjs / build-backend.mjs / smoke.mjs
├─ build/                   # 图标等打包资源
└─ package.json             # 根：electron + electron-builder 脚本
```

## 1. 运行模型（三层）

- 前端**只**与本机 `127.0.0.1` 随机端口通信，绝不访问外网（AI 分析请求也由 Python 后端发出）。
- Electron 主进程 `child_process.spawn` 静默拉起后端（`windowsHide: true`），后端 `port=0` 由系统分配空闲端口。
- 后端启动完成后输出**一行**握手 JSON 到 stdout（前缀固定）：
  ```
  __SECRETGATOR_READY__ {"port":51234,"token":"<64位hex>","pid":1234,"version":"0.1.0","dev":false}
  ```
  Electron 解析后：先做健康检查，通过再创建/显示窗口；前端通过 `window.secretgator.getRuntime()` 拿到 `{apiBase, token, version, dev}`。
- 后端同时把同一份握手写入 `<configDir>/runtime.json`（供调试与崩溃排查，不参与生产逻辑）。
- 退出：Electron `before-quit` 时对子进程执行 `taskkill /pid <pid> /T /F`（Windows）或 `SIGTERM`（其他平台），确保无孤儿进程；后端自身也监听 SIGTERM/SIGINT 优雅退出。

### 1.1 端口与 token 安全

- 后端只监听 `127.0.0.1`，token 为启动时 `secrets.token_hex(32)` 生成的一次性值。
- **除 `GET /api/health` 外所有接口**要求请求头 `X-DR-Token: <token>`（也接受 `Authorization: Bearer <token>`），否则 `401 {"detail":"缺少或无效的本地令牌"}`。
- CORS 仅允许 `http://localhost:*`、`http://127.0.0.1:*`、`file://`（Origin `null`）、`app://secretgator`。

### 1.2 开发模式（`--dev`）

- 后端 `python -m app.main --dev`：固定端口 `8765`，令牌固定 `dev-local-token`（同时仍接受随机 token），`dev:true` 写入握手。
- 前端在 Electron 桥不存在时（直接浏览器打开 Vite 页面）回退到 `VITE_DR_DEV_API`（默认 `http://127.0.0.1:8765`）+ `VITE_DR_DEV_TOKEN`（默认 `dev-local-token`）。
- 生产构建**绝不**启用 `--dev`。

## 2. HTTP 接口

### 2.1 `GET /api/health`（免 token）

```json
{ "status": "ok", "version": "0.1.0", "mode": "local",
  "ner": "rule+dict", "encryption": "dpapi", "max_text_length": 200000 }
```

### 2.2 `POST /api/redact`（免联网）

请求：
```json
{ "text": "原始日志文本", "options": { "enable_ner": true } }
```
- `text` 必填，`1..200000` 字符；超长返回 `413`，`detail` 为中文提示（含实际长度与上限）。
- `options.enable_ner` 默认 `true`；`false` 时只跑正则层（前端"快速模式"）。

响应：
```json
{
  "redacted_text": "连接 192.168.1.10 使用 <IP_ADDRESS_1> ...",
  "entities": [
    { "type": "IP_ADDRESS", "original": "192.168.1.10",
      "placeholder": "<IP_ADDRESS_1>", "occurrences": 2 }
  ],
  "spans": [
    { "start": 17, "end": 33, "type": "IP_ADDRESS", "placeholder": "<IP_ADDRESS_1>", "original": "192.168.1.10" }
  ],
  "stats": { "total": 5, "by_type": { "IP_ADDRESS": 2 }, "elapsed_ms": 12, "text_length": 300 }
}
```
- `spans` 的 `start/end` 是**脱敏后文本**的下标（左闭右开，**UTF-16 码元**，与浏览器 JS 字符串下标一致，含 emoji 时也不会错位），前端据此精确高亮，不得自行按字符串搜索定位。
- `entities` 按首次出现顺序返回；同一实体在全文只出现一条并带 `occurrences`。
- 占位符一律 `<TYPE_N>` 形式，`N` 按类型独立从 1 递增，同一原文（大小写归一后）复用同一个编号。

### 2.3 `POST /api/analyze`（需外网 + 用户 Key）

请求：
```json
{ "redacted_text": "...", "instruction": "可选：用户自定义分析要求" }
```
- 服务端**二次兜底校验**：再次扫描强格式密钥/私钥/连接串凭据，命中则 `400`，`detail` 例：
  `检测到疑似未脱敏的敏感信息（API_KEY），已阻止发送。请重新脱敏后再试。`
- 成功时返回 `text/event-stream`，逐块推送，**每个事件只有一行 `data: <json>`**，以空行分隔：

```
data: {"type":"start","model":"gpt-4o-mini"}

data: {"type":"delta","text":"分析结果片段"}

data: {"type":"done","finish_reason":"stop","usage":{"prompt_tokens":10,"completion_tokens":20}}

data: {"type":"error","code":"AUTH_FAILED","message":"API Key 无效或已过期，请在设置中检查。"}
```
- 前端必须能处理 4 种 `type`；`done` 与 `error` 互斥且为终止事件。
- 错误码与中文文案统一：`AUTH_FAILED` / `RATE_LIMITED` / `INSUFFICIENT_QUOTA` / `MODEL_NOT_FOUND` / `TIMEOUT` / `NETWORK_OFFLINE` / `BAD_REQUEST` / `SERVER_ERROR` / `CONFIG_MISSING`。
- 明确要求：**不接受原文入参**（前端只传脱敏文本）；后端也绝不把 `redacted_text` 或密钥写入日志。

### 2.4 配置接口（本地凭据管理）

- `GET /api/config` → `{ "base_url": "...", "model": "...", "has_api_key": true, "key_hint": "sk-…c3f1", "key_source": "file|env|none", "encrypted": true }`（绝不返回明文 key）
- `PUT /api/config` → body `{ "base_url"?, "model"?, "api_key"?, "clear_api_key"?: false }`，返回同 `GET` 结构。
- `POST /api/config/test` → `{ "ok": true, "message": "连接成功（312ms）", "latency_ms": 312 }`，失败时 `ok:false` + 中文 `message`。
- 配置目录：优先 `--config-dir` 参数（Electron 传 `app.getPath('userData')`），否则 `%APPDATA%\SecretGator`。
- 密钥存储：Windows 用 DPAPI（`CryptProtectData`，通过 `ctypes`，无额外依赖）加密后 base64 存入 `config.json` 的 `api_key_enc` 字段；非 Windows 或无 DPAPI 时明文存 `api_key` 并在 `GET /api/config` 返回 `encrypted:false`（界面提示风险）。密钥来源优先级：请求级临时 key（analyze 可选 `api_key` 字段）> 配置文件 > 环境变量 `SECRETGATOR_API_KEY`。
- 键名候选：`SECRETGATOR_API_KEY`、`SECRETGATOR_BASE_URL`、`SECRETGATOR_MODEL`。

## 3. 脱敏流水线规格

顺序固定：**正则极速层 → 软隐私层 → 占位符映射层**（正则先跑，密钥类明文不进 NER）。

### 3.1 强格式类型（正则层）

| 类型 | 说明 |
|---|---|
| `API_KEY` | OpenAI `sk-*`、`sk-ant-*`、AWS `AKIA*`、GitHub `ghp_/gho_/ghu_/ghs_/ghr_/github_pat_*`、Slack `xox[baprs]-*`、Google `AIza*`、Stripe `sk_live_*`、SendGrid `SG.*`、通用 `api_key=xxx` 赋值形态 |
| `PRIVATE_KEY` | `-----BEGIN ... PRIVATE KEY-----` 到 `END` 的整块 PEM |
| `JWT` | 三段 base64url（`eyJ...`） |
| `IP_ADDRESS` | IPv4（校验 0-255，排除版本号上下文）；IPv6 需 8 段或含 `::` 且 ≥3 段 |
| `EMAIL` | 常规邮箱 |
| `PHONE_NUMBER` | 中国手机号 `1[3-9]xxxxxxxxx`（允许 `+86`/空格/连字符），不做随机数字误伤 |
| `ID_CARD` | 18 位居民身份证（**必须**通过加权校验位校验）或 15 位老格式 |
| `BANK_CARD` | 16-19 位数字且通过 Luhn 校验 |
| `CONNECTION_STRING` | `scheme://user:pass@host[:port]/db` 全串（mysql/postgres/redis/mongodb/amqp/jdbc 等）、`password=xxx`、`--password xxx`、`密码：xxx`、`pwd=xxx` |
| `MAC_ADDRESS` | 6 组十六进制，`:` 或 `-` 分隔 |
| `INTERNAL_HOST` | `*.internal`、`*.local`、`*.corp`、`*.lan`、`*.intra` 主机名 |
| `WECHAT` | 微信/WeChat 线索词后的账号（`微信：w2500145146`） |
| `QQ` | QQ/QQ号线索词后的 5~12 位数字 |
| `BIRTH_DATE` | 出生日期/生日/出生年月线索词后的日期（`2006.02`、`2000-01-02`、`2000年1月2日`） |
| `AGE` | 年龄/年纪线索词后的 1~2 位数字 |
| `CERTIFICATE` | 证书编号/证书号/获奖编号/资格证号后的编号（`2025SXGL0534`、`XBS-25-3149`） |
| `STUDENT_ID` | 学号/学籍号/工号/员工号后的账号 |

### 3.2 软隐私类型（软隐私层，零下载）

| 类型 | 触发方式 |
|---|---|
| `PERSON` | 中文姓氏表 + 1~2 字名（线索词：`我叫`/`联系人`/`姓名`/`作者`/`负责人`、称谓后缀 `先生/女士/老师/经理/总/总监/工程师`、简历式 `X求职意向`），英文 `First Last` 与全大写姓氏 `WANG Yuhan` |
| `ORGANIZATION` | 机构后缀（`有限公司/股份有限公司/集团/银行/医院/大学/学院/研究院/科技/信息技术/事务所/工作室/中心/厂`）+ 前置 2~12 字；或线索词 `公司名称/单位/院系/学校/毕业院校：` |
| `LOCATION` | 省市县区地名词表 + `省/市/区/县/镇/街道/路/村` 后缀；或线索词 `地址/籍贯/现居/所在地：` |
| `MAJOR` | 线索词 `专业：` 后的专业名称 |

要求：
- 软隐私层默认开启，可用 `options.enable_ner=false` 关闭。
- **误杀护栏**：`version 1.2.3.4`、`v1.2.3`、`12:30:45`、`2024-01-02`、`39.9042,116.4074`（两段坐标）都不得被识别为 IP；纯数字串（订单号、时间戳）不得识别为手机号/银行卡；`1.2.3` 三段版本号不是 IP。
- 所有实现必须支持中文与英文混排，且保持幂等：对同一输入重复调用输出完全一致。

## 4. 前端交互规格

- 无边框窗口 + 自绘标题栏（`-webkit-app-region: drag`），右侧窗口控制（最小化/最大化/关闭）经 preload `window.secretgator.window.minimize()` 等调用。
- 暗黑极客风：近黑底（`#0b0d10` 系）、荧光青/紫强调色、等宽字体展示文本、细边框、微光状态点。
- 布局：左侧"原始文本"（可编辑 textarea/代码区）、右侧"脱敏结果"（只读高亮 + 复制）、顶部状态灯（离线/在线 + 后端健康）、底部操作区（脱敏、清空、示例、"AI 智能分析"禁用直到脱敏完成）、右侧/底部可折叠"占位符映射表"、设置抽屉（Base URL / Model / API Key / 连接测试）、AI 分析结果面板（流式逐字渲染）。
- 交互硬约束：
  1. 后端未就绪时输入区禁用并显示"本地引擎启动中…"骨架；
  2. AI 分析按钮在**未产生脱敏结果或结果已被编辑失效**时禁用；
  3. 原文变更后，旧的脱敏结果标记为过期（灰显并提示"内容已变更，请重新脱敏"），且 AI 按钮立即禁用；
  4. 复制按钮复制脱敏文本；映射表可逐条还原（复制回原文映射）。
- 状态灯三态：`connecting`（黄）/`ready`（绿，显示"本地引擎就绪 · 离线可用"）/`error`（红，附重试）；健康检查每 5s 轮询 `/api/health` 一次（失败时指数退避，最长 30s）。

## 5. 打包与交付

- `electron-builder` 目标：`nsis`（安装包）+ `portable`（免安装单文件），产物在 `dist_electron/`。
- PyInstaller：`--onefile` 产出 `secretgator-backend.exe`（`backend/dist/secretgator-backend.exe`），作为 `extraResources` 打进安装包，运行时 `process.resourcesPath` 定位。
- 图标：`build/icon.ico`（256px，多尺寸可后续补）。
- 安装包体积目标 < 120MB（不含 Electron 缓存时以实测为准）。

## 6. 后端内部接口（模块之间，实现者必须遵守）

```python
# app/redactor/types.py
class EntityType(str, Enum):  # 与 §3 的 TYPE 字符串一一对应
    API_KEY, PRIVATE_KEY, JWT, IP_ADDRESS, EMAIL, PHONE_NUMBER, ID_CARD,
    BANK_CARD, CONNECTION_STRING, MAC_ADDRESS, INTERNAL_HOST, WECHAT, QQ,
    BIRTH_DATE, AGE, CERTIFICATE, STUDENT_ID,
    PERSON, ORGANIZATION, LOCATION, MAJOR

# app/redactor/pipeline.py
@dataclass(frozen=True)
class RedactOptions: enable_ner: bool = True
@dataclass
class RedactResult:
    redacted_text: str
    entities: list[dict]   # [{type, original, placeholder, occurrences}]
    spans: list[dict]      # [{start, end, type, placeholder, original}] 基于 redacted_text
    stats: dict            # {total, by_type, elapsed_ms, text_length}
def redact(text: str, options: RedactOptions | None = None) -> RedactResult: ...

# app/redactor/regex_layer.py
def find_strong_secrets(text: str) -> list[dict]:
    """兜底防呆：只返回强格式命中 [{type, original, start, end}]，供 /api/analyze 校验。"""

# app/settings.py
@dataclass
class Credentials:
    base_url: str; model: str; api_key: str; key_source: str  # file|env|request|none
def config_dir() -> Path
def load_credentials(key_override: str | None = None) -> Credentials
def config_view() -> dict
def save_config(payload: dict) -> dict
def test_connection(creds: Credentials) -> dict  # {ok, message, latency_ms}

# app/analyzer.py
async def stream_analysis(creds: Credentials, redacted_text: str,
                          instruction: str | None) -> AsyncIterator[dict]:
    """产出 §2.3 的 4 类事件 dict（type=start|delta|done|error）。"""
```

## 7. 验收清单（必须逐条可验证）

1. `pytest` 全绿（含误杀回归样例）。
2. 断网状态（禁用网卡/断网）下 `/api/redact` 与界面脱敏正常。
3. 同一实体多次出现编号一致；IP 与 PERSON 号段不串。
4. 未带 token 的 `/api/redact` 返回 401。
5. `/api/analyze` 收到原文式密钥时 400 拦截。
6. 前端构建通过（`npm run build`），Electron 启动后窗口出现且后端被拉起、关闭后无残留进程。
7. PyInstaller 产物在干净 shell 中可启动并响应 `/api/health`。
