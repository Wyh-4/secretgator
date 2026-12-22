#!/usr/bin/env bash
# =============================================================================
# SecretGator 网关中间件 —— 一键部署脚本（服务器端）
#
# 完成：依赖检查 → 专用用户 → venv → systemd 常驻 → 出站白名单（强制经过）
#       → （可选）nginx HTTPS 反代 → 验证。
#
# 用法（在仓库根目录执行；或把 backend/ 与本脚本一起传到服务器）：
#   SECRETGATOR_UPSTREAM_KEY=sk-xxx bash scripts/deploy-gateway.sh
#
# 可选环境变量：
#   SECRETGATOR_BASE_URL         上游 OpenAI 兼容地址（默认 https://api.deepseek.com/v1）
#   SECRETGATOR_MODEL            模型名（默认 deepseek-chat）
#   SECRETGATOR_GATEWAY_PORT     网关端口（默认 8766）
#   SECRETGATOR_GATEWAY_HOST     监听地址（默认 0.0.0.0；配了 HTTPS 域名自动改 127.0.0.1）
#   SECRETGATOR_RATE_LIMIT       每 IP 每分钟限速（默认 60，0=不限）
#   SECRETGATOR_ALLOW_IPS        IP 白名单（逗号分隔 CIDR，空=不限）
#   SECRETGATOR_AUDIT            审计开关（默认 1）
#   SECRETGATOR_HTTPS_DOMAIN     可选：已有站点域名（走 https://域名/gateway/v1）
#   SECRETGATOR_INSTALL_DIR      安装目录（默认 /opt/secretgator）
#   SECRETGATOR_EGRESS_OFF=1     关闭出站白名单（默认开启）
#   额外参数：--dry-run 只打印动作；--rotate-key 轮换网关密钥
#
# 幂等：可重复执行；网关密钥只在首次生成（除非 --rotate-key）。
# 详见 docs/DEPLOY.md
# =============================================================================
set -euo pipefail

# ---------------------------------------------------------------- 参数解析
DRY_RUN=0
ROTATE_KEY=0
for a in "$@"; do
  case "$a" in
    --dry-run) DRY_RUN=1 ;;
    --rotate-key) ROTATE_KEY=1 ;;
    *) echo "未知参数: $a"; exit 2 ;;
  esac
done

run() { if [ "$DRY_RUN" = 1 ]; then echo "[dry] $*"; else "$@"; fi; }

# dry-run 感知的文件写入：stdin → 文件（dry 模式只打印、不落盘）
write_file() {
  local p="$1"
  if [ "$DRY_RUN" = 1 ]; then echo "[dry] write $p"; cat > /dev/null; else cat > "$p"; fi
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "$SCRIPT_DIR")"
APP_SRC="$REPO_ROOT/backend/app"
INSTALL_DIR="${SECRETGATOR_INSTALL_DIR:-/opt/secretgator}"
GW_PORT="${SECRETGATOR_GATEWAY_PORT:-8766}"
GW_HOST="${SECRETGATOR_GATEWAY_HOST:-0.0.0.0}"
UPSTREAM_BASE="${SECRETGATOR_BASE_URL:-https://api.deepseek.com/v1}"
UPSTREAM_MODEL="${SECRETGATOR_MODEL:-deepseek-chat}"
UPSTREAM_KEY="${SECRETGATOR_UPSTREAM_KEY:-}"
RATE_LIMIT="${SECRETGATOR_RATE_LIMIT:-60}"
ALLOW_IPS="${SECRETGATOR_ALLOW_IPS:-}"
AUDIT_ON="${SECRETGATOR_AUDIT:-1}"
HTTPS_DOMAIN="${SECRETGATOR_HTTPS_DOMAIN:-}"

log() { echo "[deploy] $*"; }
warn() { echo "[deploy] ⚠ $*" >&2; }

if [ "$(id -u)" -ne 0 ]; then echo "请用 root 运行（需要建用户/写 systemd/iptables）"; exit 1; fi
if [ -z "$UPSTREAM_KEY" ]; then echo "缺少 SECRETGATOR_UPSTREAM_KEY（上游模型 API Key）"; exit 1; fi

# ---------------------------------------------------------------- 0. Python 3.8+
find_python() {
  for c in python3.11 python3.10 python3.9 python3.8 python3; do
    if command -v "$c" >/dev/null 2>&1; then
      v=$("$c" -c 'import sys; print(sys.version_info[:2])' 2>/dev/null || echo "(0,0)")
      major=$(echo "$v" | tr -d '() ' | cut -d, -f1)
      minor=$(echo "$v" | tr -d '() ' | cut -d, -f2)
      if [ "$major" -gt 3 ] || { [ "$major" -eq 3 ] && [ "$minor" -ge 8 ]; }; then
        echo "$c"; return 0
      fi
    fi
  done
  return 1
}
PYTHON="$(find_python || true)"
if [ -z "$PYTHON" ]; then
  echo "未找到 Python 3.8+。CentOS 7: yum install -y python38（remi 源）；Ubuntu/Debian: apt install -y python3"
  exit 1
fi
log "Python: $PYTHON ($($PYTHON --version 2>&1))"

# ---------------------------------------------------------------- 1. 专用用户
if id secretgator >/dev/null 2>&1; then
  log "用户 secretgator 已存在"
else
  run useradd -r -s /usr/sbin/nologin secretgator
  log "已创建用户 secretgator"
fi

# ---------------------------------------------------------------- 2. 目录 + 源码 + venv
run mkdir -p "$INSTALL_DIR/app/redactor/data" "$INSTALL_DIR/config"
run cp -a "$APP_SRC"/__init__.py "$APP_SRC"/settings.py "$APP_SRC"/analyzer.py \
         "$APP_SRC"/gateway.py "$APP_SRC"/gateway_server.py "$INSTALL_DIR/app/" 2>/dev/null || \
  { echo "找不到源码，请确认在仓库根目录运行，或先上传 backend/app 到 $INSTALL_DIR/app"; exit 1; }
run cp -a "$APP_SRC"/redactor "$INSTALL_DIR/app/" 2>/dev/null || true

if [ ! -x "$INSTALL_DIR/venv/bin/python" ]; then
  run "$PYTHON" -m venv "$INSTALL_DIR/venv"
  log "已创建 venv"
fi
REQ="$REPO_ROOT/backend/requirements-gateway.txt"
[ -f "$REQ" ] || REQ="$INSTALL_DIR/requirements-gateway.txt"
run "$INSTALL_DIR/venv/bin/pip" install -q --disable-pip-version-check -r "$REQ"
log "依赖已安装（fastapi/uvicorn/openai/httpx/pydantic）"

# ---------------------------------------------------------------- 3. 密钥（首次生成，重跑复用）
if [ ! -f "$INSTALL_DIR/gateway_key.txt" ] || [ "$ROTATE_KEY" = 1 ]; then
  if [ "$DRY_RUN" = 1 ]; then
    log "[dry] 生成网关密钥（跳过写入）"
    GW_KEY="dry-run-placeholder"
  else
    KEY="$(openssl rand -hex 16)"
    printf '%s' "$KEY" > "$INSTALL_DIR/gateway_key.txt"
    chmod 600 "$INSTALL_DIR/gateway_key.txt"
    log "已生成网关密钥（600 权限）：$INSTALL_DIR/gateway_key.txt"
    GW_KEY="$KEY"
  fi
else
  log "复用已有网关密钥（--rotate-key 可轮换）"
  GW_KEY="$(cat "$INSTALL_DIR/gateway_key.txt")"
fi

# ---------------------------------------------------------------- 4. 环境文件 + 归属
write_file "$INSTALL_DIR/gateway.env" <<EOF
SECRETGATOR_API_KEY=$UPSTREAM_KEY
SECRETGATOR_BASE_URL=$UPSTREAM_BASE
SECRETGATOR_MODEL=$UPSTREAM_MODEL
SECRETGATOR_GATEWAY_KEY=$GW_KEY
SECRETGATOR_CONFIG_DIR=$INSTALL_DIR/config
SECRETGATOR_RATE_LIMIT=$RATE_LIMIT
SECRETGATOR_ALLOW_IPS=$ALLOW_IPS
SECRETGATOR_AUDIT=$AUDIT_ON
EOF
run chmod 600 "$INSTALL_DIR/gateway.env"
run chown -R secretgator:secretgator "$INSTALL_DIR"
log "环境文件：$INSTALL_DIR/gateway.env（600）"

# ---------------------------------------------------------------- 5. systemd
SVC=/etc/systemd/system/secretgator-gateway.service
[ -f "$SVC" ] && run cp -a "$SVC" "$SVC.bak"
write_file "$SVC" <<EOF
[Unit]
Description=SecretGator LLM privacy gateway (middleware)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=secretgator
Group=secretgator
EnvironmentFile=$INSTALL_DIR/gateway.env
ExecStart=$INSTALL_DIR/venv/bin/python -m app.gateway_server --host $GW_HOST --port $GW_PORT
WorkingDirectory=$INSTALL_DIR
Restart=always
RestartSec=3
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
EOF
run systemctl daemon-reload
run systemctl enable --now secretgator-gateway
sleep 2
if [ "$DRY_RUN" != 1 ]; then
  systemctl is-active --quiet secretgator-gateway && log "网关服务 active" || warn "网关服务未启动，journalctl -u secretgator-gateway 查日志"
fi

# ---------------------------------------------------------------- 6. 出站白名单（强制经过）
if [ "${SECRETGATOR_EGRESS_OFF:-0}" != "1" ]; then
  if ! command -v ipset >/dev/null 2>&1; then
    warn "缺少 ipset，跳过出站白名单（Debian: apt install ipset；CentOS: yum install ipset）"
  else
    write_file "$INSTALL_DIR/apply_egress.sh" <<'EGRESS'
#!/bin/bash
# 幂等：只有网关用户能直连模型供应商 IP；每天/开机重申（应对规则被重写）
set -e
PROVIDERS="api.deepseek.com api.openai.com api.anthropic.com"
GW_USER="secretgator"
ipset list llm-providers >/dev/null 2>&1 || ipset create llm-providers hash:ip timeout 86400
ipset flush llm-providers
for d in $PROVIDERS; do
  for ip in $(getent ahostsv4 "$d" 2>/dev/null | awk '{print $1}' | sort -u); do
    ipset add llm-providers "$ip" -exist 2>/dev/null || true
  done
done
iptables -D OUTPUT -m set --match-set llm-providers dst -m owner --uid-owner "$GW_USER" -j ACCEPT 2>/dev/null || true
iptables -D OUTPUT -m set --match-set llm-providers dst -j REJECT 2>/dev/null || true
iptables -I OUTPUT 1 -m set --match-set llm-providers dst -m owner --uid-owner "$GW_USER" -j ACCEPT
iptables -I OUTPUT 2 -m set --match-set llm-providers dst -j REJECT
EGRESS
    chmod +x "$INSTALL_DIR/apply_egress.sh"
    run bash "$INSTALL_DIR/apply_egress.sh"
    (crontab -l 2>/dev/null | grep -v apply_egress; \
     echo "@reboot $INSTALL_DIR/apply_egress.sh > /dev/null 2>&1"; \
     echo "15 4 * * * $INSTALL_DIR/apply_egress.sh > /dev/null 2>&1") | run crontab -
    log "出站白名单已生效 + cron 重申（@reboot / 每天 4:15）"
  fi
else
  log "出站白名单已按 SECRETGATOR_EGRESS_OFF=1 跳过"
fi

# ---------------------------------------------------------------- 7. nginx HTTPS 反代（可选）
if [ -n "$HTTPS_DOMAIN" ]; then
  GW_HOST=127.0.0.1  # 反代后公网只留 HTTPS 入口
  run sed -i "s/--host 0.0.0.0/--host 127.0.0.1/" "$SVC"
  run systemctl daemon-reload
  run systemctl restart secretgator-gateway
  CONF="$(grep -l "$HTTPS_DOMAIN" /etc/nginx/conf.d/*.conf 2>/dev/null | head -1 || true)"
  if [ -z "$CONF" ]; then
    warn "未找到包含 server_name $HTTPS_DOMAIN 的 nginx 配置，跳过反代（请手动加 /gateway/ 反代，见 docs/DEPLOY.md）"
  else
    run cp -a "$CONF" "$CONF.bak.$(date +%Y%m%d%H%M%S)"
    if [ "$DRY_RUN" = 1 ]; then
      echo "[dry] 插入 nginx 反代（$CONF）"
    else
    "$PYTHON" - "$CONF" "$HTTPS_DOMAIN" "$GW_PORT" <<'PYEOF'
import re, sys
path, domain, port = sys.argv[1], sys.argv[2], sys.argv[3]
content = open(path).read()
if "location /gateway/" in content:
    print("[deploy] nginx 反代已存在，跳过")
    sys.exit(0)
m = re.search(r"server_name\s+([^;]*)" + re.escape(domain) + r"[^;]*;", content)
if not m:
    print("[deploy] 未匹配到 server_name，跳过"); sys.exit(2)
start = content.rfind("server {", 0, m.start())
loc = content.find("location / {", start)
if loc < 0:
    print("[deploy] 该 server 块无 location / ，跳过"); sys.exit(3)
block = (
    "    # SecretGator 网关反代（HTTPS 入口，SSE 流式不缓冲）\n"
    "    location /gateway/ {\n"
    f"        proxy_pass http://127.0.0.1:{port}/;\n"
    "        proxy_http_version 1.1;\n"
    "        proxy_set_header Host $host;\n"
    "        proxy_set_header X-Real-IP $remote_addr;\n"
    "        proxy_set_header X-Forwarded-For $remote_addr;\n"
    "        proxy_set_header X-Forwarded-Proto $scheme;\n"
    "        proxy_buffering off;\n"
    "        proxy_cache off;\n"
    "        proxy_read_timeout 300s;\n"
    "        proxy_send_timeout 300s;\n"
    "        chunked_transfer_encoding on;\n"
    "    }\n\n    "
)
open(path, "w").write(content[:loc] + block + content[loc:])
print("[deploy] nginx 反代已插入")
PYEOF
    fi
    if nginx -t 2>/dev/null; then
      run systemctl reload nginx
      log "HTTPS 入口就绪：https://$HTTPS_DOMAIN/gateway/v1"
    else
      warn "nginx -t 失败，已还原？请检查 $CONF"
    fi
  fi
fi

# ---------------------------------------------------------------- 8. 结果
echo
echo "=========================================================="
echo " 部署完成"
echo " 网关密钥文件（600）：$INSTALL_DIR/gateway_key.txt"
echo " 客户端 base_url：http(s)://<服务器>:${GW_PORT}/v1"
[ -n "$HTTPS_DOMAIN" ] && echo " 客户端 HTTPS base_url：https://${HTTPS_DOMAIN}/gateway/v1"
echo " 审计日志：journalctl -u secretgator-gateway | grep gateway-redact"
echo " 回滚出站白名单：iptables -D OUTPUT -m set --match-set llm-providers dst -j REJECT"
echo "=========================================================="
