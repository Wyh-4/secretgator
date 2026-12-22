# 把 SecretGator 做成 AI Agent 隐私中间件：候选形态技术调研

> 调研目标：一个 AI agent（computer-use / 读本地文件 / 截图 / 剪贴板后操作电脑）在把本地原始数据交给大模型之前，先经过 SecretGator 脱敏，做到"AI 获取本机信息前隐私已脱敏"。
>
> 本文只引用一手来源（官方 spec、官方文档、GitHub 源码/README、本仓库源码），每个结论后标注 `(来源: URL)`。
> 内部源码事实以本仓库文件路径为据（本仓库即 github.com/Wyh-4/secretgator 的本地检出，目录名为 DataRedactor，后端服务标题为 "SecretGator 本地核心"）。

---

## 0. 背景：SecretGator 现状盘点（脱敏中间件化的"原材料"）

要评估集成成本，先明确 SecretGator 已经有什么、接口长什么样（以下均据本仓库源码）：

- **本地 FastAPI 后端**：`create_app()` 只监听 `127.0.0.1`，随机端口 + 一次性本地 token（`x-dr-token` 或 `Authorization: Bearer`），不对外网开放 `(来源: backend/app/main.py)`。
- **脱敏流水线**：正则极速层（IP / API Key / 邮箱 / 手机号 / 身份证 / 连接串等强格式）→ NER 软隐私层（人名/公司/地名，rule+dict）→ 占位符映射层，返回 `redacted_text` + `entities`（含 type / original / placeholder）+ `spans` + `stats` `(来源: backend/app/main.py, backend/app/redactor/pipeline.py)`。
- **已有接口面**：`POST /api/redact`（脱敏）、`POST /api/analyze`（BYOK 流式分析，SSE，服务端再扫一遍强格式密钥兜底拒发）、`POST /api/extract`（PDF/Word/TXT/Markdown 本地提取文字）、`POST /api/ocr`（本地 OCR 图片）、`GET|PUT /api/config`、`POST /api/config/test` `(来源: backend/app/main.py)`。
- **BYOK 分析**：用 OpenAI Python SDK + `base_url` 覆盖实现 OpenAI 兼容调用，默认 `https://api.openai.com/v1`，支持任意 `http(s)://` 的 Base URL；密钥 DPAPI 加密存本地 `config.json` `(来源: backend/app/analyzer.py, backend/app/settings.py)`。

结论：SecretGator 已经是一个"本地脱敏服务"（带文件提取、OCR、占位符映射、BYOK OpenAI 兼容出口）。把它"中间件化"的关键是**把 `/api/redact` 这个纯函数式脱敏能力，接到某个能截断 AI 数据流的插入点（seam）上**。下面逐个评估 5 类候选形态。

---

## 1. MCP（Model Context Protocol）server

### 1.1 spec 官方位置与核心概念

MCP 官方规范在 `modelcontextprotocol.io`，采用**版本化 URL**：`https://modelcontextprotocol.io/specification/2025-06-18`、`/2025-11-25`、`/2026-07-28`（最新）`(来源: https://modelcontextprotocol.io/specification/2025-06-18)`。

协议定义三层角色 `(来源: https://modelcontextprotocol.io/specification/2025-06-18)`：

- **Host（宿主）**：发起连接的 LLM 应用（如 Claude Desktop、IDE）。
- **Client（客户端）**：宿主内的连接器。
- **Server（服务端）**：对外提供上下文与能力的程序。

Server 可提供四类特性（Features）`(来源: https://modelcontextprotocol.io/specification/2025-06-18)`：

- **Resources（资源）**：供用户或模型读取的"上下文/数据"，server 控制返回内容。
- **Prompts（提示）**：给用户的模板化消息/工作流。
- **Tools（工具）**：供模型执行的函数（`tools/list` 发现、`tools/call` 调用）。
- **Sampling（采样）**：server 主动向 client 请求一次 LLM 补全（`sampling/createMessage`）。

**重要变更**：Sampling 与 roots、logging 自 2025-11-25 起"软弃用"，2026-07-28 版（SEP-2577）正式弃用，官方给出的迁移方向是"server 直接对接 LLM Provider API"，而不是通过 client 采样 `(来源: https://modelcontextprotocol.io/seps/2577-deprecate-roots-sampling-and-logging)`。这意味着**不能把"脱敏—还原"闭环建立在 sampling 之上**。

### 1.2 能否作为"脱敏前置层"

能，而且是 MCP 的**一等公民**用法——因为 **server 拥有对返回内容的完全控制权**：

- **提供 `read_file_redacted` 这类 tool**：agent 调 tool → SecretGator 后端 `/api/redact` → 只把 `redacted_text` 交回模型，原文永不进入上下文。
- **在 resource 读取时拦截**：MCP 的 resource 读取（`resources/read`）返回值由 server 决定，SecretGator 可以在返回前对文本做脱敏 `(来源: https://modelcontextprotocol.io/specification/2025-06-18)`。

但必须诚实指出其边界：MCP 是**显式 opt-in 的协议**，不是网络层透明拦截。要让 agent 走这条脱敏通道，必须满足：

1. 宿主把 SecretGator 注册为该 agent 的 MCP server（例如 Claude Desktop 的 `mcpServers` JSON 配置 `(来源: https://modelcontextprotocol.io/docs/2026-07-28/develop/connect-local-servers)`）。
2. agent 实际调用的是你暴露的 tool/resource，而不是它自带的原生文件工具——**模型仍可通过其它路径（原生 Read、`cat`、`@` 引用）绕过**。

所以 MCP 的"透明性"是**部分透明**：对"走 MCP 通道的调用"透明，但对"没走 MCP 的调用"完全不设防。

### 1.3 宿主生态

官方维护客户端能力矩阵页 `https://modelcontextprotocol.io/clients`，列出的主流宿主包括 **Claude Desktop、Claude Code、Cursor、Zed** 等（社区第三方 registry 统计 60+ 客户端，以官方页为准）`(来源: https://modelcontextprotocol.io/clients)`。Claude Desktop 是典型的"只靠 MCP 拿外部数据"的宿主，其文件能力即通过 filesystem MCP server 提供 `(来源: https://modelcontextprotocol.io/docs/2026-07-28/develop/connect-local-servers)`。

### 1.4 与 SecretGator 集成成本

**低**。SecretGator 的 `/api/redact` 已是无状态纯函数，包一层 MCP tool（或 resource）即可：

- 用 Python MCP SDK 起一个 stdio/streamable-HTTP server，`read_file_redacted(path)` 内部调 `POST /api/redact`（带本地 token）。
- 复用现有占位符映射，天然支持"同一实体同一编号"，模型仍可读懂上下文。

成本点在于：MCP 传输层（stdio / SSE / streamable HTTP）的接入与宿主配置分发；以及"如何保证 agent 只能通过它拿数据"这一治理问题，MCP 本身不解决。

---

## 2. 本地 LLM 网关/代理（LiteLLM proxy / Portkey / 自建 OpenAI 兼容代理）

### 2.1 工作原理与插入点

这一类是**在"发往 LLM 的 HTTP 请求"上做前置层**：agent 的 `base_url` 指向本地网关 → 网关拿到完整 request body（含 messages、tool 结果、base64 截图）→ 脱敏 → 转发到上游模型 → 可选地对 response 还原。

- **LiteLLM**：开源、自托管，提供"统一 OpenAI 格式、drop-in 兼容、自托管 Gateway(Proxy)" `(来源: https://docs.litellm.ai/docs/index)`。插入点是一组 **proxy-only 钩子**：`async_pre_call_hook`（发往模型前修改请求）、`async_moderation_hook`（并行检查）、`async_post_call_success_hook` / `async_post_call_streaming_hook`（改非流式/流式响应）`(来源: https://docs.litellm.ai/docs/proxy/call_hooks)`；还可用 `CustomGuardrail` 做"改输入/拦截" `(来源: https://docs.litellm.ai/docs/proxy/guardrails/custom_guardrail)`。
- **LiteLLM 已内置 Presidio PII 脱敏 guardrail**：`guardrails: [{ guardrail: presidio, mode: "pre_call" }]` 在调用前把 `CREDIT_CARD/EMAIL_ADDRESS/PERSON/US_SSN` 等按 `MASK` 或 `BLOCK` 处理，`output_parse_pii: true` 时还会把响应里的占位符还原成原文 `(来源: https://docs.litellm.ai/docs/tutorials/presidio_pii_masking)`。这证明"网关里做脱敏+还原"是被官方教程背书的成熟形态。
- **Portkey**：开源网关（Rust，`github.com/Portkey-AI/gateway`）。提供 **`before_request_hooks`（输入 guardrail，发往 LLM 前）与 `after_request_hooks`（输出 guardrail）**，且**流式响应也支持**输入/输出 guardrail `(来源: https://portkey.ai/docs/product/guardrails)`；另支持"Bring Your Own Guardrails"以 webhook 形式在 `beforeRequestHook`/`afterRequestHook` 挂外部脱敏服务 `(来源: https://portkey.ai/docs/integrations/guardrails/bring-your-own-guardrails)`。
- **自建 OpenAI 兼容代理**：本质同 LiteLLM，手写一个 `/v1/chat/completions` 转发器，在转发前调 SecretGator `/api/redact`，转发后按映射表还原。控制力最强但需自己维护路由/流式/重试。

### 2.2 成熟度与透明性

- 成熟度：**高**。LiteLLM / Portkey 均为生产级、开源、支持流式；钩子机制文档完整。
- 透明性：**对上层 AI 完全透明**——agent 只看到"我调的是一个 OpenAI 兼容地址"，无感知地在中间被脱敏。这是 5 类形态里最接近"无感前置层"的。

### 2.3 与 SecretGator 集成成本（能否复用 BYOK）

**极低，且天然复用 BYOK**。SecretGator 的 `/api/analyze` 用 `AsyncOpenAI(base_url=creds.base_url)`，而 `normalize_base_url` 明确接受 `http://` 与 `https://` 任意地址 `(来源: backend/app/analyzer.py, backend/app/settings.py)`。因此两条集成路径都是"改配置，不改代码"：

1. **把 SecretGator 的 Base URL 指到本地网关**（如 `http://127.0.0.1:4000`），让 LiteLLM/Portkey 的 pre-call 钩子调 SecretGator `/api/redact` 做脱敏——SecretGator 从"脱敏后发给模型"升级为"模型流量的统一脱敏前置层"。
2. **反向复用**：SecretGator 作为 LiteLLM 的一个自定义 guardrail/webhook 后端，被网关回调。

集成成本集中在：写一个 LiteLLM `CustomGuardrail` 或 Portkey webhook 适配器（几十行），把脱敏逻辑指向本地 `/api/redact`；还原逻辑复用现有 `entities` 映射表。

---

## 3. 透明 HTTP/HTTPS MITM 代理（mitmproxy 等）

### 3.1 工作原理与插入点

mitmproxy 是一个支持 TLS 的拦截式 HTTP 代理，用 Python addon 脚本对流量做实时检查与改写，支持 HTTP/1、HTTP/2、HTTP/3 与 WebSocket，插入点是**网络层**——每个请求/响应在转发前后都可被 addon 修改 `(来源: https://docs.mitmproxy.org/stable/overview-features/, https://docs.mitmproxy.org/stable/concepts-howmitmproxyworks/)`。理论上可以：识别发往 `api.openai.com` / `api.anthropic.com` 等上游的请求 → 解析 JSON body → 调 SecretGator 脱敏 → 改写后转发 → 响应按需还原。

### 3.2 证书/加密难点（关键障碍）

HTTPS 中间人拦截的前提是**客户端信任 mitmproxy 生成的 CA 证书**：必须把 mitmproxy CA 安装进客户端的系统/应用信任库；一旦上游用**证书固定（certificate pinning）**或双向 TLS，拦截即失败 `(来源: https://docs.mitmproxy.org/stable/concepts-certificates/)`。对 AI agent 的实际影响：

- 现代官方 SDK/CLI（OpenAI、Anthropic、Claude Code、Claude Desktop）普遍**校验证书**，有的还有自身信任链；要让它们走 MITM，需要在 OS 层或特定应用层注入 CA，且**未必所有 agent 都尊重系统代理设置**（很多 SDK 直连、忽略 `HTTP_PROXY`）。
- 流式响应（SSE）改写需要 addon 逐 chunk 处理，比网关侧复杂。

### 3.3 成熟度与透明性

- 成熟度：mitmproxy 本身很成熟（安全测试标配工具）。
- 透明性：**网络层完全透明**（agent 无感知），但代价是**强入侵**（要动系统信任库 + 强制流量走代理 + 面对证书固定）。

### 3.4 与 SecretGator 集成成本

**高且脆弱**。集成成本不在 SecretGator 侧（`/api/redact` 直接可调），而在**让所有 agent 稳定地被中间人且信任你的 CA**——这一步在桌面端、官方 CLI、云 SDK 上都很不可靠。适合作为"最后兜底/审计"，不适合作为主链路。

---

## 4. computer-use 类 agent 的实际数据流与可控注入点

### 4.1 OpenAI computer use

OpenAI 通过 Responses API 的 `computer` 工具实现 computer-use：模型收到的截图是 **`computer_screenshot` 内容**（base64 图片），动作由**你实现的 executor**（示例中的 `tools.run` 处理器）执行——即**截图是你自己的代码截的，在返回给模型前你拥有脱敏时机** `(来源: https://developers.openai.com/api/docs/guides/tools-computer-use, https://developers.openai.com/api/docs/guides/tools-computer-use-integration)`。官方**没有内置脱敏/过滤器**，插入点 = 你自写的截图/动作 executor。

### 4.2 Anthropic computer use

Anthropic 的 `computer` 工具（及配套 computer-use skill）同样由**真实 executor 捕获屏幕并返回 PNG bytes**（`BetaComputerScreenshotInput`/`BetaScreenshotResult`，`media_type: image/png`，base64）`(来源: https://platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool)`。插入点 = executor 捕获屏幕后、返回给模型前，可对截图做 OCR + 脱敏。

### 4.3 Claude Code

Claude Code 的数据流是**内置工具**（Bash、Read、Write、Edit、Glob 等）+ **hooks**：

- `PreToolUse` 在"Claude 生成工具参数之后、处理工具调用之前"触发，可匹配 Read/Bash/Glob 等工具名，能 `deny` 或通过 stdout 输出 JSON 提供 `updatedInput` 改写工具参数 `(来源: https://code.claude.com/docs/en/hooks)`。
- **关键限制**：hook 收到的是工具参数（Read 是 `tool_input.file_path` 绝对路径），**不是文件内容本身**；而且 Claude Code 会把 `@` 引用文件的内容**在组 prompt 阶段直接插入**，此时**不触发任何 PreToolUse hook（包括匹配 Read 的）** `(来源: https://code.claude.com/docs/en/hooks)`。因此"用 hook 透明脱敏 Read 内容"存在两处漏点：① 拿不到内容只能改路径；② `@` 引用绕过 hook。hook 更适合做**阻断/改写路径**，不适合做内容级脱敏。

### 4.4 Claude Desktop

Claude Desktop 拿外部文件基本**只通过 MCP server**（filesystem MCP 等），无通用 hook 体系 `(来源: https://modelcontextprotocol.io/docs/2026-07-28/develop/connect-local-servers)`。插入点 = MCP（回到第 1 节）。

### 4.5 小结

| Agent | 模型如何拿到本机数据 | 可控注入点 | 是否有官方"脱敏过滤器" |
|---|---|---|---|
| OpenAI computer use | 截图(base64) 由 executor 返回 | 你自写的截图 executor | 无 |
| Anthropic computer use | 截图(PNG base64) 由 executor 返回 | 你自写的 executor | 无 |
| Claude Code | Read/Bash/Glob 等内置工具 + `@` 引用插入 | PreToolUse hook（改参/阻断）；但拿不到内容、`@` 绕过 | 无 |
| Claude Desktop | 主要通过 MCP server | MCP server 的 tool/resource | 无 |

结论：**没有任何一家官方提供"文件/截图内容级脱敏过滤器"**；但每家都有一个可控注入点（executor / hook / MCP server / base_url），SecretGator 应针对不同 agent 选对应 seam。

---

## 5. 现有 DLP/脱敏的"中间件化"实践（可参照的集成范式）

### 5.1 Microsoft Presidio（已转交 Data Privacy Stack）

Presidio 提供**识别（analyzer）+ 脱敏（anonymizer）**两模块，支持**Python SDK / Docker / Kubernetes / HTTP REST 服务**多种形态，另有 image redactor（OCR + 图片脱敏）与 structured（结构化数据）`(来源: https://presidio.dataprivacystack.org/)`。它已从 `microsoft/presidio` 转交社区，仓库现为 `github.com/data-privacy-stack/presidio` `(来源: https://github.com/data-privacy-stack/presidio)`。

**关键的"中间件化"官方样例**：Presidio 文档明确给出"用 LiteLLM proxy 对 LLM 调用做 PII Masking"与"用 AISIX AI Gateway 保护 LLM 请求"两个 Docker 样例 `(来源: https://presidio.dataprivacystack.org/, samples/docker/litellm)`。这印证：**"DLP 引擎 + LLM 网关 pre-call 钩子"是当前被官方认可的中间件化范式**，与 SecretGator 最贴合。

### 5.2 Nightfall

Nightfall 是**SaaS 云 DLP**，以 **API + SDK**（`pip install nightfall`，`scan` API + 预定义 Detection Rule UUID）被嵌入数据管道（Snowflake、Zendesk、New Relic 等官方教程）`(来源: https://help.nightfall.ai/developer-api/tutorials/datastore_protection/snowflake)`。范式是**作为云服务被调用**，非本地、非透明代理。

### 5.3 Pangea Redact

Pangea Redact 是**云端 API + SDK**（`redact(text, options)`，按 ruleset / JSONPath 规则脱敏），调用走 `aws.us.pangea.cloud` 等云端域名，用 token 鉴权 `(来源: https://pangea.cloud/docs/redact/, https://pangea.cloud/docs/sdk/js/redact)`。范式同样是**云服务调用**，非本地。

### 5.4 集成范式归纳

| 范式 | 代表 | 是否本地 | 是否透明 | 适合 SecretGator 参考 |
|---|---|---|---|---|
| 作为服务调用（REST/SDK） | Nightfall、Pangea、Presidio REST | Presidio 可本地；N/P 云端 | 否（需显式调用） | 参考 Presidio 本地 REST |
| 内嵌 SDK | Presidio Python | 可本地 | 否 | 可复用（SecretGator 即本地引擎） |
| 网关/代理前置 | LiteLLM+Presidio、Portkey hook、AISIX | 可本地 | 是（对上层无感） | **最贴合** |

---

## 6. 综合对比与推荐

### 6.1 逐形态结论

| 形态 | 插入点(seam) | 成熟度 | 对 AI/上层是否透明 | 与 SecretGator 集成成本 |
|---|---|---|---|---|
| MCP server | 协议层：tool/resource 返回值 | 高（协议稳定，但 sampling 已弃用） | 部分透明（仅走 MCP 的调用） | 低（包一层 `/api/redact`） |
| 本地 LLM 网关/代理 | HTTP 请求体（发往 LLM 前） | 高（LiteLLM/Portkey 生产级） | **完全透明**（改 base_url 即无感） | **极低（复用 BYOK base_url）** |
| HTTP/HTTPS MITM 代理 | 网络层 | 工具成熟，但对 AI agent 链路脆弱 | 完全透明但强入侵 | 高（证书信任 + 流量劫持不可靠） |
| computer-use executor / hook | 截图 executor / Claude Code hook / MCP | 各自可用，但无官方脱敏过滤器 | 因 agent 而异 | 中（需逐 agent 适配 executor） |
| 现成 DLP 中间件 | 服务/SDK/网关 | 高（Presidio 生态最全） | 网关形态透明 | 低（SecretGator 可扮演 Presidio 的本地角色） |

### 6.2 三问回答

- **哪个形态最适合"AI 获取本机信息前脱敏"？** → **本地 LLM 网关/代理（LiteLLM 或自建 OpenAI 兼容代理）**。它是唯一在"数据即将交给模型"这一最终出口做统一前置的形态，且 request body 里已包含文件内容、tool 结果、base64 截图等**所有本机信息**，脱敏覆盖最完整；LiteLLM 官方已内置 Presidio pre-call 脱敏 + 输出还原这一成熟范式 `(来源: https://docs.litellm.ai/docs/tutorials/presidio_pii_masking)`。
- **哪个最透明？** → **LLM 网关（及 MITM 代理）**都对上层完全透明，但 MITM 因证书/劫持不可靠而落选，故**透明且可靠的是 LLM 网关**——agent 只改一个 `base_url`，无任何感知 `(来源: https://docs.litellm.ai/docs/index)`。
- **哪个集成成本最低？** → **LLM 网关，因 SecretGator 已有 OpenAI 兼容 BYOK**，`base_url` 指向本地网关即可复用，几乎零代码改动 `(来源: backend/app/settings.py, backend/app/analyzer.py)`。MCP server 次之（需写传输层适配）。

### 6.3 明确推荐排序

1. **本地 LLM 网关/代理（首选）**：把 SecretGator `/api/redact` 接成 LiteLLM `CustomGuardrail`（pre-call 脱敏 + post-call 用现有占位符映射还原），或直接自建一个极简 OpenAI 兼容代理。复用 BYOK，透明、覆盖全、成本最低。
2. **MCP server（补充/显式通道）**：为 Claude Desktop / Claude Code 暴露 `read_file_redacted` / `redact_text` 等 tool 与脱敏 resource，作为"显式、可审计"的脱敏入口。
3. **computer-use executor 适配（按需）**：在自写的截图/动作 executor 里对截图先 OCR 再 `/api/redact`，覆盖 OpenAI/Anthropic computer-use 场景（它们没有官方过滤器，只能靠 executor）。
4. **Claude Code hook（局部防线）**：用 `PreToolUse` 阻断高危路径读取、改写路径，作为辅助而非主链路（因拿不到文件内容、`@` 引用绕过）。
5. **MITM 代理（不推荐主用）**：证书信任与流量劫持对官方 SDK/CLI 太脆弱，仅作审计兜底。

**一句话落地建议**：主链路选"本地 OpenAI 兼容网关前置脱敏"（复用 SecretGator 的 BYOK 与占位符映射），辅以"SecretGator MCP server"作为显式工具入口，computer-use 场景在自写 executor 里对截图脱敏——三者在 SecretGator 侧都只复用同一个 `/api/redact`。
