# 竞品调研：Microsoft Presidio 与 Private AI（现 Limina）

> 调研对象：开源本地优先敏感数据脱敏桌面工具 SecretGator（github.com/Wyh-4/secretgator）的两家直接竞品。
> 调研日期：2026-12-17。
> 来源政策：本文只引用一手来源——官方文档、GitHub 源码与 README、官方定价页、官方博客/白皮书。每条关键结论均标注 `(来源: URL)`。
> 数据获取说明：本调研环境无法直接访问 `github.com` 域名（网络受限），GitHub 仓库内容改经 `cdn.jsdelivr.net/gh/...` 镜像与 GitHub 官方 API 的 badges（`img.shields.io`，数据源自 GitHub API）读取，内容与原始仓库一致；此类来源已在正文注明。

---

## 一、Microsoft Presidio

### 1. 定位

Presidio 是一个开源的**敏感数据识别与去标识化（de-identification）工具集**，用于在文本和图像中识别信用卡号、姓名、位置、社保号、比特币钱包、电话号码、财务数据等私有实体，并对其进行匿名化/脱敏。官方自述为“帮助敏感数据得到妥善管理与治理，提供快速的**识别（identification）**与**匿名化（anonymization）**模块”。(来源: https://presidio.dataprivacystack.org/)

> **重大事实更新：Presidio 已不再是“微软项目”。** 该项目已完成从 Microsoft 所有到独立社区治理的迁移，现托管于 GitHub 组织 **Data Privacy Stack**，官方仓库为 `github.com/data-privacy-stack/presidio`，文档域名为 `presidio.dataprivacystack.org`（原 `microsoft.github.io/presidio` 与 `microsoft/presidio` 会重定向过去）。微软支持了这一迁移。(来源: https://presidio.dataprivacystack.org/project_transition/)

### 2. 可识别实体类型：数量与种类

官方文档列出的**预定义实体约 100 种**，分为以下几组（以下分组数量为本文对官方表格的逐条计数）：

- **全球通用（15 种）**：`CREDIT_CARD`、`CRYPTO`（比特币）、`DATE_TIME`、`EMAIL_ADDRESS`、`GEO_COORDINATES`、`IBAN_CODE`、`IP_ADDRESS`、`MAC_ADDRESS`、`NRP`（国籍/宗教/政治团体）、`LOCATION`、`PERSON`、`PHONE_NUMBER`、`MEDICAL_LICENSE`、`URL`、`UUID`。
- **国家/地区分组（18 个分组，约 77 种）**：美国（SSN、护照、驾照、银行账号、ITIN、MBI、NPI、医疗类识别号等 13 种）、英国（NHS、NINO、驾照、护照、邮编、车牌 6 种）、西班牙（NIF/NIE/护照 3 种）、意大利（5 种）、波兰（PESEL 1 种）、新加坡（NRIC/UEN 2 种）、澳大利亚（ABN/ACN/TFN/Medicare 4 种）、印度（PAN/Aadhaar/车牌/选民/护照/GSTIN 6 种）、芬兰（1 种）、韩国（驾照/FRN/护照/BRN/RRN 5 种）、尼日利亚（2 种）、菲律宾（护照/TIN/UMID 3 种）、加拿大（SIN/邮编 2 种）、瑞典（2 种）、南非（10 种）、泰国（TNIN 1 种）、土耳其（2 种）、德国（税号/税码/护照/身份证/社保/医保/车牌/工商登记号/邮编 9 种）。
- **医疗/临床（8 种）**：`MEDICAL_DISEASE_DISORDER`、`MEDICAL_MEDICATION`、`MEDICAL_THERAPEUTIC_PROCEDURE`、`MEDICAL_CLINICAL_EVENT`、`MEDICAL_BIOLOGICAL_ATTRIBUTE`、`MEDICAL_BIOLOGICAL_STRUCTURE`、`MEDICAL_FAMILY_HISTORY`、`MEDICAL_HISTORY`（由 NER 模型识别）。

此外，Presidio 支持**自定义实体识别器（custom recognizer）**，也可接入 Azure AI Language PII、Azure Health Data Services PHI 等第三方云端检测器作为 remote recognizer（可选）。(来源: https://presidio.dataprivacystack.org/supported_entities/ ；完整 Markdown 原文: https://cdn.jsdelivr.net/gh/data-privacy-stack/presidio@main/docs/supported_entities.md)

### 3. 架构

官方定义的模块为 4 个（注意：任务描述中的“de-identify”并非独立模块，而是 **anonymizer 的职责**——官方原文为“De-identify detected PII entities using different operators”）：

1. **Presidio analyzer**：文本中的 PII 识别。
2. **Presidio anonymizer**：用不同算子（redact/mask/hash/encrypt/replace 等）对已识别实体做去标识化（de-identify）。
3. **Presidio image redactor**：用 OCR + PII 识别对**图像**中的 PII 文本进行脱敏。
4. **Presidio structured**：结构化/半结构化数据中的 PII 识别。

识别链路为“analyzer 识别 → 返回带偏移量的实体 → anonymizer 替换”。(来源: https://presidio.dataprivacystack.org/)

### 4. 部署方式

- **Python 库（pip）**：`pip install presidio_analyzer` / `presidio_anonymizer` / `presidio_image_redactor`；支持 Python 3.11–3.14；需自装至少一个 NLP 引擎（spaCy 默认 / transformers / stanza）。(来源: https://presidio.dataprivacystack.org/installation/)
- **Docker 容器（REST API）**：`presidio-analyzer`（端口 3000→宿主 5002）、`presidio-anonymizer`（5001）、`presidio-image-redactor`（5003），基于 Flask 暴露 REST 端点。镜像已从 `mcr.microsoft.com/presidio-*` 迁移到 `ghcr.io/data-privacy-stack/presidio-*`（旧 MCR 镜像不再更新）。(来源: https://presidio.dataprivacystack.org/installation/)
- **其他**：PySpark、Kubernetes、App Service、从源码构建等。(来源: https://presidio.dataprivacystack.org/)

### 5. 是否可完全本地/离线运行

**可以。** pip 安装与 Docker 部署均为本地运行；NLP 模型（spaCy/Stanza/transformers）本地下载。云端 Azure AI Language / AHDS 只是**可选的** remote recognizer，不接入即可完全离线。(来源: https://presidio.dataprivacystack.org/installation/ ；https://presidio.dataprivacystack.org/analyzer/languages/)

### 6. 准确性来源

Presidio 的识别来源是**混合的**：预训练 NER 模型 + 正则 + 规则逻辑 + 校验和（checksum）+ 上下文词增强。NER 引擎默认为 **spaCy `en_core_web_lg`**，可切换 **Stanza** 或 **transformers**（如 `en_core_web_trf`，医疗实体默认用 HuggingFace `blaze999/Medical-NER`）。支持 GPU 加速（可选）。(来源: https://presidio.dataprivacystack.org/analyzer/nlp_engines/spacy_stanza/ ；https://presidio.dataprivacystack.org/supported_entities/)

### 7. 社区规模

约 **12k stars、225 contributors**（2026-12，经 GitHub API / shields.io 读取，指向迁移后的仓库 `github.com/data-privacy-stack/presidio`）。(来源: https://img.shields.io/github/stars/data-privacy-stack/presidio.json ；https://img.shields.io/github/contributors/data-privacy-stack/presidio.json)

### 8. 已知局限（尤其中文支持与维护方）

- **维护方变更**：项目已由微软移交社区治理（Data Privacy Stack），官方明确“项目不由任何商业实体拥有或运营”，由社区贡献者与志愿者维护，并设有技术指导委员会（TSC）。这意味着后续维护强度依赖社区而非微软官方。(来源: https://presidio.dataprivacystack.org/project_transition/)
- **中文默认不支持**：官方文档明确“默认配置只包含英文的识别器与模型”；要支持其他语言需**自行**下载对应语言的 NLP 模型并**改写/新建识别器**（每个 recognizer 只支持一种语言）。内置实体表**没有任何中国专属实体**（无中国身份证、手机号、统一社会信用代码等）。
- **中文/日文全角字符问题**：官方专门提示，中文/日文输入法产生的全角字符（如 `１２３`）无法被 ASCII 正则与模型匹配，需先做文本归一化。(来源: https://presidio.dataprivacystack.org/analyzer/languages/)
- 官方自带免责声明：自动检测无法保证找到所有敏感信息，需额外系统与保护。(来源: https://presidio.dataprivacystack.org/)

### 9. 许可证

**MIT**（迁移后仍为 MIT）。项目非商业实体所有，可自由使用/修改/商用。(来源: https://presidio.dataprivacystack.org/project_transition/)

---

## 二、Private AI（现 Limina）

### 1. 定位与更名

Private AI 是一个**面向企业的商业闭源“去标识化引擎”**，主打基于**机器学习（ML）/神经网络的上下文感知**识别与脱敏，覆盖文本、图像、音频与文档。官方自我定位：“stateless, container-based entity detection and redaction engine”，强调“数据不出环境、不与任何第三方共享”。(来源: https://docs.private-ai.com/introduction.md)

> **更名事实**：Private AI 已更名为 **Limina**（官方站点 `getlimina.ai`，文档站点 `docs.private-ai.com` 现显示为 “Limina Docs” 并链接到 `getlimina.ai`）。官方文档与站点均保留“Limina（前身 Private AI）”这一连续性，API/功能/部署未变。(来源: https://docs.private-ai.com/introduction ；https://www.getlimina.ai/en/pricing)

### 2. 产品形态

- **自托管容器（主形态）**：CPU 版或 GPU 版容器，部署在客户本地/VPC/on-prem；通过 **REST API** 访问。官方 FAQ：“Limina 以容器形式部署在你的本地环境或 VPC；你的数据永不离开你的基础设施”。也可经 AWS、Snowflake、Azure 市场部署。
- **SaaS 云版**：数据在 Limina 云端处理（可选）。
- **SDK/客户端**：提供 Python thin-client、JS/Python 示例仓库（`privateai/deid-examples`）。
- 容器镜像**非公开下载**，需经客户门户/联系获取访问权限。(来源: https://www.getlimina.ai/en/pricing ；https://raw.githubusercontent.com/privateai/deid-examples/main/README.md ；https://docs.private-ai.com/introduction.md)

### 3. 支持实体类型

**50+ 种实体类型**，分四组：**PII**（约 45 种：NAME、SSN、EMAIL_ADDRESS、PHONE_NUMBER、IP_ADDRESS、DRIVER_LICENSE、PASSPORT_NUMBER、LOCATION 及其子类、AGE、DOB、OCCUPATION、PASSWORD、USERNAME 等）、**Health Information**（CONDITION、DRUG、MEDICAL_PROCESS、BLOOD_TYPE 等 7 种）、**PCI**（CREDIT_CARD、CVV、BANK_ACCOUNT、ROUTING_NUMBER 等 5 种）、**Beta 实体**（CREDIT_SCORE、MEDICAL_CODE、DATE_OF_DEATH 等 13 种）。合规覆盖 **GDPR、CPRA、HIPAA Safe Harbor、魁北克 Law 25、日本 APPI**，并区分 PII / PHI / PCI / CCI（企业机密信息）分组。(来源: https://docs.private-ai.com/entities/supported-entity-types.md)

### 4. 支持语言（含中文）

**14 种核心语言 + 39 种扩展语言 = 53 种语言**。其中：

- **简体中文（zh-Hans，中国/新加坡）为核心支持**，且支持**文本 + 音频 + 文件**三类输入；
- **粤语/繁体（zh-Hant）为扩展支持**。

官方营销页口径为“50+ 实体类型、52 语言”；文档口径为“49+ 语言（14 核心 + 39 扩展）”。(来源: https://docs.private-ai.com/languages.md ；https://www.getlimina.ai/en/pricing)

### 5. 公开定价 / 联系销售

官方定价页（无公开单价，商业版为“报价/联系销售”）：

- **Starter：免费** —— 每天最多 75 次 API 调用（10 次/分钟），文件限制 250KB（txt/json/csv/xml）/4MB（其他）。
- **Batch：按量报价（Volume Pricing）** —— 一次性大批量数据处理，需“Get a quote”。
- **Enterprise：定制报价（Custom Pricing）** —— 承诺用量、无按次消耗计费；混合/区域部署、多集群、固定模型版本、专属 CSM、自定义 SLA。

即：除免费试用档外，**没有公开的每 token/每调用价格，商业使用一律走销售/定制报价**。(来源: https://www.getlimina.ai/en/pricing)

### 6. 是否本地/离线

**可以本地化，但需商业授权。** 容器部署在客户自己的基础设施内，官方宣称“数据永不离开你的基础设施——处理过程中不离开、永远不离开；无第三方访问、无出站调用”。因此满足数据主权/本地化合规。(来源: https://www.getlimina.ai/en/pricing ；https://docs.private-ai.com/introduction.md)

### 7. 目标客户

企业级，集中在**医疗健康、制药/生命科学、金融服务、客服中心（Contact Center）、保险**。官方列出的客户/背书包括 Boehringer Ingelheim、Providence Health、MUFG、Zurich Insurance、Deloitte、RBC、Tokio Marine、Be My Eyes、Semalytix、Rilla、GPTNL TNO 等；宣称“企业生产环境每月数十亿次 API 调用”。(来源: https://www.getlimina.ai/en)

### 8. 许可证

**闭源商业产品**，无公开开源许可证。官方公开的只有示例仓库 `privateai/deid-examples`（示例脚本）；核心引擎与容器镜像需经客户门户/联系销售获取，商业使用为定制授权。这与 Presidio（MIT）形成鲜明对比。(来源: https://raw.githubusercontent.com/privateai/deid-examples/main/README.md ；https://www.getlimina.ai/en/pricing)

### 9. 技术路线（关键）

Private AI/Limina 明确以 **ML 上下文识别**替代规则/正则：官方文档直接批评“legacy de-identification systems rely on rule-based PII detectors, which are usually made up of regular expressions (regexes)……it is tough to develop rule or regex-based systems that perform well on real world data. To this end, Limina relies on the latest advancements in Machine Learning (ML) to identify PII based on context.”并强调其覆盖 ASR 错误、OCR 错误、手写表单、多语言混用等“脏数据”。(来源: https://docs.private-ai.com/introduction.md)

---

## 三、相对 SecretGator 的差异点

下表按任务要求的五个维度对比（SecretGator 事实取自其官方 README：https://cdn.jsdelivr.net/gh/Wyh-4/secretgator@main/README.md）。

| 维度 | Presidio | Private AI / Limina | SecretGator |
|---|---|---|---|
| **本地离线** | ✅ 完全本地（pip/Docker，模型本地；云端 recognizer 可选） | ✅ 容器本地部署，数据不出环境（但需商业授权） | ✅ 离线优先，脱敏 100% 本地、无网络 |
| **BYOK（自带 OpenAI Key）** | ❌ 无此概念（纯脱敏库/服务，不接 LLM） | ❌ 无此概念（去标识化引擎，不把结果发给你的 LLM） | ✅ 核心特性：自带 base_url/model/key，直连 OpenAI 兼容端点 |
| **中文支持** | ⚠️ 默认仅英文，无中国实体；中文需自配模型+改 recognizer，全角字符需归一化 | ✅ 简体中文为核心支持（文本/音频/文件），繁体粤语扩展；53 语言 | ✅ 中文规则内建：身份证校验和、微信、QQ、中文姓氏、机构后缀、院系、学生证、专业、籍贯等 |
| **OCR** | ✅ image-redactor 用 Tesseract（需另装 OCR 引擎） | ✅ 支持图像（另有 ASR/音频） | ✅ 内建 PP-OCRv4（模型打包、无下载）+ PDF/docx 本地提取，输出可编辑草稿 |
| **桌面端 GUI** | ❌ 无（库/服务；官方 demo 是 Streamlit 网页示例） | ❌ 无（企业容器 + REST；无桌面 GUI） | ✅ Electron 桌面 GUI（React/Vite，无框架窗口） |

其它关键差异：

- **产品形态**：Presidio 是“库/服务”（开发者自己组装），Private AI 是“企业容器+销售”，SecretGator 是“零配置桌面应用（Windows 安装包，约 99–450 MB）”。
- **许可证**：Presidio MIT；Private AI 闭源商业；SecretGator MIT。
- **识别机制**：Presidio = 预训练 NER（spaCy/Stanza/transformers）+ 规则；Private AI = ML 上下文识别；SecretGator = 正则 + 字典/线索规则（非 NER）。

---

## 四、诚实结论

### 1. 这两家是否已经覆盖了 SecretGator 想做的事？

**在“脱敏/去标识化”这一底层能力上，是的，且远远覆盖。** Presidio（开源、MIT、约 100 种实体、NER、图像/结构化、Docker/K8s）在技术宽度上已经覆盖了 SecretGator 的核心脱敏功能；Private AI/Limina（ML、53 语言、50+ 实体、含中文核心、文本/图像/音频/文档）则在检测精度与语言覆盖上更进一步。

**但在“SecretGator 想做的具体产品形态”上，两家都没有覆盖。** SecretGator 的定位是“**把日志/简历粘进 ChatGPT 之前，本机一键脱敏 + 自带 OpenAI Key 送分析**”的端到端桌面工作流。Presidio 是库/服务，需要用户自己搭 UI 与调用链；Private AI 是企业级容器、走销售、无桌面 GUI、也不把脱敏结果送回“你自己的 LLM”。这一“个人开发者桌面端、零配置、BYOK 闭环”的缝隙，两家都未占。(来源: https://cdn.jsdelivr.net/gh/Wyh-4/secretgator@main/README.md ；https://presidio.dataprivacystack.org/ ；https://www.getlimina.ai/en)

### 2. SecretGator 在纯技术能力上能否超过它们？

**不能。** 且差距是**可验证**的：

- **识别机制**：Presidio 用预训练 NER 模型（默认 `en_core_web_lg`，可换 transformers）识别 PERSON/LOCATION/ORG 等；Private AI 用 ML 上下文识别并官方声称规则系统在真实数据上表现差。而 SecretGator 的 README 自述：“Soft privacy is **dictionary + cue rules, not a learned NER model**”，并承认“罕见姓名或没有后缀的机构可能被漏掉”。(来源: https://cdn.jsdelivr.net/gh/Wyh-4/secretgator@main/README.md ；https://presidio.dataprivacystack.org/analyzer/nlp_engines/spacy_stanza/ ；https://docs.private-ai.com/introduction.md)
- **实体覆盖**：Presidio 约 100 种 vs Private AI 50+ 种 vs **SecretGator 21 种**。(来源: 三者对应文档，同上)
- **语言**：Private AI 53 语言（简体中文核心）；Presidio 默认英文、可配置多语言但中文需自建；SecretGator 仅中文+英文规则，无多语言 NER。(来源: https://docs.private-ai.com/languages.md ；https://presidio.dataprivacystack.org/analyzer/languages/ ；https://cdn.jsdelivr.net/gh/Wyh-4/secretgator@main/README.md)
- **数据形态**：Presidio 支持图像（OCR 脱敏）与结构化数据；Private AI 支持文本/图像/音频/文档；SecretGator 支持文本 + OCR 图像 + PDF/docx 提取（此处 SecretGator 已做到桌面端内建，不算短板，但底层仍依赖 OCR 而非语义识别）。(来源: https://presidio.dataprivacystack.org/ ；https://www.getlimina.ai/en ；https://cdn.jsdelivr.net/gh/Wyh-4/secretgator@main/README.md)

**结论：在“识别准确率、实体广度、多语言、语义理解”这四个纯技术维度，SecretGator 落后于 Presidio，更落后于 Private AI。** SecretGator 的优势不在“纯技术能力”，而在产品形态与场景贴合。

### 3. 唯一可能存在的一丝缝隙

SecretGator 的缝隙不是“技术更强”，而是**一个尚未被两家占位的“产品-场景”组合**：

1. **零配置桌面 GUI + 本地脱敏 + 一键 BYOK 送 LLM 的闭环**：Presidio 是库/服务、Private AI 是企业容器+销售，都没有把“脱敏 → 人工复核高亮 → 用你自己的 OpenAI 兼容 Key 流式分析”做成一个双击即用的桌面产品。SecretGator 的双阶段门禁（`/api/redact` 无网络、`/api/analyze` 只收已脱敏文本并二次扫描、密钥 DPAPI 加密、仅回环端口+一次性 token）正是面向“个人把敏感内容粘进 LLM”这个高频刚需场景的一体化实现。(来源: https://cdn.jsdelivr.net/gh/Wyh-4/secretgator@main/README.md)
2. **中文“简历/日志”专用规则 + 本地 OCR/文档提取**：Private AI 的 zh 是通用 NER，不针对中文学生证号、专业、院系、籍贯、微信/QQ、身份证校验和这类“简历场景”细粒度实体；SecretGator 用中文规则做到了（21 种实体中多数是中文场景专用），并把 PP-OCRv4 模型打包进安装包、无网即可 OCR，输出“可编辑草稿”让人工兜底。这个“中文个人文档场景的细粒度规则 + 桌面端本地 OCR”组合，两家都没有直接提供。(来源: https://cdn.jsdelivr.net/gh/Wyh-4/secretgator@main/README.md)

> **一句话判断**：SecretGator 无法在“检测技术”上超越 Presidio/Private AI；它唯一的生存缝隙是**“个人开发者桌面端、离线优先、BYOK 到自有 LLM、中文简历/日志专用规则 + 本地 OCR/文档提取”这一具体工作流的一体化产品体验**，而两家竞品分别是“需要自己搭的库/服务”和“面向企业的销售型容器”，都不做这个桌面场景。

---

## 附：一手来源清单

**Presidio**
- 官方文档首页：https://presidio.dataprivacystack.org/
- 项目迁移公告：https://presidio.dataprivacystack.org/project_transition/
- 支持实体列表：https://presidio.dataprivacystack.org/supported_entities/ （Markdown 原文: https://cdn.jsdelivr.net/gh/data-privacy-stack/presidio@main/docs/supported_entities.md）
- 安装/部署：https://presidio.dataprivacystack.org/installation/
- 多语言支持：https://presidio.dataprivacystack.org/analyzer/languages/
- spaCy/Stanza NLP 引擎：https://presidio.dataprivacystack.org/analyzer/nlp_engines/spacy_stanza/
- GitHub 仓库：https://github.com/data-privacy-stack/presidio （stars/contributors 经 GitHub API badges: https://img.shields.io/github/stars/data-privacy-stack/presidio.json 、https://img.shields.io/github/contributors/data-privacy-stack/presidio.json）

**Private AI / Limina**
- 官方文档（Limina Docs，即 docs.private-ai.com）：https://docs.private-ai.com/introduction （Markdown: https://docs.private-ai.com/introduction.md）
- 支持实体类型：https://docs.private-ai.com/entities/supported-entity-types （Markdown: https://docs.private-ai.com/entities/supported-entity-types.md）
- 支持语言：https://docs.private-ai.com/languages （Markdown: https://docs.private-ai.com/languages.md）
- 官方定价页：https://www.getlimina.ai/en/pricing
- 官方主页：https://www.getlimina.ai/en
- 官方示例仓库（README）：https://raw.githubusercontent.com/privateai/deid-examples/main/README.md

**SecretGator**
- 官方 README：https://cdn.jsdelivr.net/gh/Wyh-4/secretgator@main/README.md （GitHub 仓库: https://github.com/Wyh-4/secretgator）
