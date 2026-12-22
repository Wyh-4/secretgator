# LLM 网关（中间件）

SecretGator 的"真·中间件"形态 #1：一个 OpenAI 兼容的本地脱敏代理。

## 定位

AI agent 把 `base_url` 指向本机网关（`http://127.0.0.1:<port>/v1`），
发往大模型的请求在**离开本机之前**先被本地脱敏——agent 无感知，
不用改任何提示词，也不用"二转"手动复制粘贴。

## 数据流

```
agent → POST /v1/chat/completions   (OpenAI 兼容请求)
      → redact_messages() 本地脱敏 message 文本（<TYPE_N> 占位符）
      → 转发到用户配置的 LLM（BYOK）
      → 流式 / 非流式原样返回
```

## 技术选型依据

见 [docs/research/ai-middleware-landscape.md](research/ai-middleware-landscape.md)。
推荐排序：**网关 > MCP server > computer-use 截图 OCR 层 > Claude Code hook > MITM（仅审计兜底）**。
关键事实：LiteLLM 官方内置 Presidio pre-call 脱敏 + 输出还原范式；MCP `sampling` 已弃用（SEP-2577）；
Claude Code hook 拿不到文件内容、`@` 引用会绕过。

## 部署

- 一键脚本（裸机/systemd + 出站白名单 + HTTPS）：[docs/DEPLOY.md](DEPLOY.md)
- Docker：`cp .env.example .env && docker compose up -d --build`
- 全配置化（网关密钥 / IP 白名单 / 限速 / 审计开关）：见 `.env.example`

## 当前范围（v1）

- ✅ 单向脱敏（message 字符串 + 多模态 text 部分）
- ✅ OpenAI 兼容流式 / 非流式
- ✅ 转发前脱敏 + 端点集成测试
- ❌ 响应还原（占位符 → 原值）
- ❌ `tool_calls[].function.arguments` 的 JSON 脱敏
- ❌ 图片内容 OCR 脱敏

## 如何使用（接线）

1. 打开 SecretGator 桌面端（后端自动启动，网关同时监听固定端口）。
2. 在「设置」里填好 API Key（网关用它转发到真实 LLM）。
3. 让任何 OpenAI 兼容客户端把 `base_url` 指向 `http://127.0.0.1:8766/v1`：

```python
from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:8766/v1", api_key="任意值，网关忽略")
client.chat.completions.create(
    model="gpt-4o-mini",
    messages=[{"role": "user", "content": "卡号 4111111111111111 有问题，帮我看下"}],
)
```

请求会在**离开本机前**被本地脱敏（`4111…` 变成 `<BANK_CARD_1>`）再转发给真实 LLM。

- 网关固定端口默认 `8766`，可用 `--gateway-port <port>` 修改，`--gateway-port 0` 关闭。
- 端口被占用时网关自动跳过，不影响主应用。

## 安全

- 网关仅监听 `127.0.0.1`（固定 8766），**免 token**——本机任意进程都能调用，适合本机信任环境；它只能"脱敏后转发"，读不到你的配置或 API Key。
- 主应用（Electron 渲染进程）仍走随机端口 + 一次性 token，两者分离。
- 下游 API Key 只存在本地配置（DPAPI），绝不透传请求 body。

## 深模块结构（codebase-design）

外部只学一个接口 `redact_messages(messages) -> messages`，脱敏流水线的全部复杂度
（正则 / 校验 / 重叠消解 / 占位符 / UTF-16 span）都藏在 `redact()` 后面。
网关是 `redact()` 这个深模块在"AI→LLM 请求"这个新 seam 上的一个 adapter。
