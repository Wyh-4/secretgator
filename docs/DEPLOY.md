# 网关中间件部署指南（DEPLOY）

把 SecretGator 部署成**小公司服务器的数据过滤层**：团队所有发往云模型的请求先经过它本地脱敏，
敏感数据不出公司网络。支持两条路径：**一键脚本**（裸机/systemd）与 **Docker**。

## 一、一键脚本（推荐）

在仓库根目录执行（或把 `backend/` 和本脚本传到服务器）：

```bash
SECRETGATOR_UPSTREAM_KEY=sk-你的上游key bash scripts/deploy-gateway.sh
```

脚本自动完成：Python 3.8+ 检查 → 专用用户 `secretgator` → venv + 最小依赖 →
生成网关密钥（600 权限）→ systemd 常驻（开机自启 + 崩溃自动拉起）→
**出站白名单（强制经过）** → （可选）nginx HTTPS 反代。

### 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `SECRETGATOR_UPSTREAM_KEY` | 必填 | 上游模型 API Key（存 600 文件，不经命令行历史） |
| `SECRETGATOR_BASE_URL` | `https://api.deepseek.com/v1` | 上游 OpenAI 兼容地址 |
| `SECRETGATOR_MODEL` | `deepseek-chat` | 模型名 |
| `SECRETGATOR_GATEWAY_PORT` | `8766` | 网关端口 |
| `SECRETGATOR_GATEWAY_HOST` | `0.0.0.0` | 监听地址（配 HTTPS 域名后自动改 `127.0.0.1`） |
| `SECRETGATOR_RATE_LIMIT` | `60` | 每 IP 每分钟限速（0=不限） |
| `SECRETGATOR_ALLOW_IPS` | 空 | IP 白名单（逗号分隔 CIDR） |
| `SECRETGATOR_HTTPS_DOMAIN` | 空 | 已有站点域名（走 `https://域名/gateway/v1`，自动插 nginx 反代并改绑回环） |
| `SECRETGATOR_EGRESS_OFF=1` | 关闭白名单 | 手动关闭出站白名单 |

参数：`--dry-run` 只打印动作；`--rotate-key` 轮换网关密钥。脚本幂等，可重复执行。

### 幂等与安全细节

- 网关密钥**只在首次生成**，重跑不会轮换（`--rotate-key` 才轮换）；
- 上游 key 与网关 key 都存 600 权限文件，不出现在命令行历史（环境变量除外，按需使用）；
- systemd 单元与 nginx 配置在修改前自动备份（`.bak` 后缀）；
- 出站白名单带 cron 重申（`@reboot` + 每天 4:15），防止安全代理/防火墙重写规则。

## 二、Docker

```bash
cp .env.example .env     # 填 SECRETGATOR_API_KEY / SECRETGATOR_GATEWAY_KEY
docker compose up -d --build
```

镜像只有 5 个 Python 包（fastapi/uvicorn/openai/httpx/pydantic），无 OCR/PDF 重依赖。
Docker 方式不包含出站白名单（iptables 匹配的是宿主机进程），需要时用一键脚本的第 6 步逻辑在宿主机上执行。

## 三、出站白名单（强制经过）的原理

"AI 必须经过网关"不是靠自觉，而是靠网络层强制：

```
ipset llm-providers = { DeepSeek / OpenAI / Anthropic 的当前 IP }   # 每天刷新
iptables OUTPUT:
  1) uid=secretgator → 供应商 IP   ACCEPT   # 只有网关能直连
  2) 其它 → 供应商 IP              REJECT   # 任何进程直连都被拒
```

验证方法：

```bash
# 直连应被秒拒（Connection refused）
curl -m 5 https://api.deepseek.com/            # → 000 / refused
# 经网关应正常
curl -X POST http://127.0.0.1:8766/v1/chat/completions \
  -H "Authorization: Bearer $(cat /opt/secretgator/gateway_key.txt)" \
  -H "Content-Type: application/json" \
  -d '{"model":"deepseek-chat","messages":[{"role":"user","content":"卡号 4111111111111111"}]}'
```

注意：若上游 IP 变更（CDN 轮换），白名单由 cron 每天刷新 ipset；极端情况下直连可能短暂恢复，
安全代理（如云安全插件）重写 iptables 后同样由 cron 重申。

## 四、HTTPS

网关默认明文 HTTP。公网使用必须加密，两种做法：

1. **复用已有域名证书（推荐、零成本）**：`SECRETGATOR_HTTPS_DOMAIN=你的域名`，脚本自动
   插入 nginx 反代（`/gateway/` 路径、SSE 流式不缓冲）并把网关改绑 `127.0.0.1`。
   客户端 base_url = `https://你的域名/gateway/v1`。
2. **子域名**：DNS 加一条 `gateway.你的域名` 的 A 记录 → certbot 签发新证书 →
   在 nginx 里配 `location /` 反代 8766。

## 五、部署后验证清单

- [ ] `systemctl is-active secretgator-gateway` → `active`
- [ ] 无密钥请求 → 401；带密钥请求 → 200 且模型回复正常
- [ ] `journalctl -u secretgator-gateway | grep gateway-redact` 出现审计行（类型+数量，无原始值）
- [ ] 直连上游域名被拒（出站白名单生效）
- [ ] 服务器重启后网关自动恢复（`systemctl enable` 已配）

## 六、回滚

```bash
# 出站白名单
iptables -D OUTPUT -m set --match-set llm-providers dst -j REJECT
iptables -D OUTPUT -m set --match-set llm-providers dst -m owner --uid-owner secretgator -j ACCEPT
ipset destroy llm-providers
# 服务
systemctl disable --now secretgator-gateway
# nginx（有 .bak 备份）
cp /etc/nginx/conf.d/<原配置>.bak.<时间戳> /etc/nginx/conf.d/<原配置> && systemctl reload nginx
```
