# SecretGator 的原理（以及为什么可以放心）

> 这里每一条都能落到可读的代码、可跑的命令或可复现的行为上。**开源就是为了让你自己验证**，而不是相信文案。

## 1. 它到底防什么

你准备把生产日志 / 报错堆栈 / 配置片段贴进云端大模型。里面可能带着 API Key、内网 IP、数据库密码、客户手机号。没有人心存恶意，但一次 Ctrl+V 就泄露了。

SecretGator 在「剪贴板里的原文」和「发给模型的文本」之间加了一道**本地、可审计的闸门**：

```
剪贴板 ──► 127.0.0.1:随机端口（本地 HTTP + 一次性 token）
              ├─ 1. 正则层        ← 先摘掉密钥类明文
              ├─ 2. 软隐私层      ← 人名 / 机构 / 地址 / 简历字段
              ├─ 3. 占位符映射层  ← <TYPE_N>，同值同号
              ▼
        安全文本（留在本机，界面高亮可核对）
              │  用户确认后，主动点「AI 智能分析」
              ▼
        你自己的 base_url + 你自己的 Key ──► 你的服务商
```

第 1–3 步**不联网**；第 4 步只在你点击后发生，只发送脱敏后的文本，只发给你自己配置的接口。

## 2. 脱敏流水线

### 2.1 为什么正则先跑 —— `backend/app/redactor/regex_layer.py`

顺序不能反：固定格式的密钥先被摘掉，软隐私扫描（看人名、地名）根本接触不到明文 Key。覆盖 OpenAI/AWS/GitHub/Slack/Google/Stripe 密钥、PEM 私钥、JWT、带账号密码的连接串、IPv4/IPv6、MAC、邮箱、手机号、身份证、银行卡、`*.internal` 内网域名、微信/QQ、出生日期、年龄、证书/学号等。

### 2.2 校验器决定「不误杀」—— `backend/app/redactor/validators.py`

正则命中还要过校验：

| 候选 | 必须通过 |
|---|---|
| IPv4 | 四段 0–255、无前导零、且不在版本号上下文（`version 1.2.3.4`、`v1.2.3`） |
| 身份证 | 出生日期合法 + 加权校验位（随机 18 位数字过不了） |
| 银行卡 | Luhn 校验、16–19 位 |
| 手机号 | 归一化后 `1[3-9]` + 9 位 |
| JWT / MAC / 邮箱 | 结构校验 |

所以 `v1.2.3`、`12:30:45`、`2024-01-02`、`39.9042,116.4074`、订单号、时间戳都活得好好的——这些都有回归测试（`backend/tests/` + `backend/samples/false_positive_cases.txt`）。

### 2.3 软隐私：词典 + 线索规则，零下载 —— `backend/app/redactor/ner_layer.py`

**运行时不下载任何模型、不联网**。人名/机构/地名来自随包分发的词表（`backend/app/redactor/data/*.txt`）加线索模式：`姓名：`、`X求职意向`、`X先生` → PERSON；`…有限公司`、`院系：` → ORGANIZATION；`地址：`、`籍贯：`、省市词表 → LOCATION；`专业：` → MAJOR。

取舍说在前面：召回不如深度学习 NER（生僻姓名、无后缀机构会漏），精确率优先。`options.enable_ner=false` 可以整层跳过。

### 2.4 占位符映射：同值同号 —— `backend/app/redactor/placeholder.py`

候选按「类型优先级 → 长度 → 位置」排序，确定性地消解重叠，然后左到右替换成 `<TYPE_N>`：

- 同一个值全文永远同一个编号（`<IP_ADDRESS_1>` 始终指同一台机器）；
- 每种类型独立号段，`<IP_ADDRESS_1>` 与 `<PERSON_1>` 不会混；
- 归一化按类型处理（手机号去分隔符、邮箱/密钥大小写不敏感）；
- 映射表只返回给本机界面、只存在内存、不落盘。

这样大模型仍能读懂「同一台机器连不上同一个库」，而不是面对一堆 `***`。

### 2.5 幂等 + 确定性

`redact(redact(text)) == redact(text)`：占位符不会被二次处理。同一输入同一版本输出逐字节一致；没有随机数、没有时钟、没有网络。

## 3. 两阶段闸门

`backend/app/main.py`

- `POST /api/redact`：接受原文，**代码里没有任何网络调用**。
- `POST /api/analyze`：只接受 `redacted_text`。发送前再跑一次 `find_strong_secrets()`，只要还残留强格式敏感信息，直接 **HTTP 400** 并返回类型，不发给模型；没配置 Key 也是 400（不是 500）。

界面同样强制：没脱敏或结果过期时「AI 智能分析」按钮禁用。但保证不依赖界面——服务端无论如何拒收原文。

## 4. 本地接口加固

- 只监听 `127.0.0.1`，端口由系统分配，不对外网开放；
- 除 `/api/health` 外全部要求 `X-DR-Token`（每次启动 `secrets.token_hex(32)` 生成，只经 IPC 交给渲染进程，不写日志、不落盘）；
- CORS 只允许本机来源；
- `access_log=False`：不记录请求内容；Electron 的 `backend.log` 会对 token 打码；
- Key 加密：Windows DPAPI（`CryptProtectData`）→ `config.json` 里是 `dpapi:…`；`GET /api/config` 只回 `key_hint`；没有 DPAPI 的平台降级明文并在界面红字提示；
- 渲染进程 `contextIsolation:true`、`nodeIntegration:false`、禁止导航与 `window.open`。

## 5. 五分钟自证

```bash
# 1) 拔网线后仍能脱敏
npm run backend
curl -s -X POST http://127.0.0.1:8765/api/redact \
  -H "X-DR-Token: dev-local-token" -H "Content-Type: application/json" \
  -d '{"text":"key=sk-proj-sample-placeholder-000000 ip=10.0.0.5"}'
# → 200，返回 <API_KEY_1> / <IP_ADDRESS_1>

# 2) 无 token → 401
# 3) analyze 收到未脱敏密钥 → 400
# 4) 跑测试
pytest backend/tests -q     # 76 项
npm run smoke               # 13 项端到端
```

## 6. 它**不**防什么（诚实清单）

- **操作系统被攻破**：同等权限的恶意程序能读内存、剪贴板、你的输入，本地工具救不了；
- **服务商的留存策略**：点了分析，脱敏文本就离开本机，受对方条款约束；占位符降低风险，但不等于法律意义上的匿名化；
- **截屏 / 录屏 / 肩窥**；
- **模型反推**：占位符的「类型」是故意保留的；如果「这份日志里存在 10.x 段 IP」本身就算敏感，请先自行处理或别用分析阶段；
- **规则式召回**：生僻姓名、无后缀机构可能漏，发送前请看一眼映射表。

## 7. 审计地图

| 关心的事 | 去看 |
|---|---|
| 正则规则 | `backend/app/redactor/regex_layer.py` |
| 校验器（校验位、误杀护栏） | `backend/app/redactor/validators.py` |
| 软隐私规则与词表 | `backend/app/redactor/ner_layer.py`、`data/` |
| 占位符编号与 span | `backend/app/redactor/placeholder.py` |
| 流水线顺序 | `backend/app/redactor/pipeline.py` |
| 路由 / token / 两阶段闸门 | `backend/app/main.py` |
| Key 存储（DPAPI） | `backend/app/settings.py` |
| Electron 壳与进程清理 | `electron/main.js`、`electron/preload.js` |
| 回归样例 | `backend/samples/`、`backend/tests/` |

MIT 协议：随便 fork、审计、改、再发布。
