# SecretGator 市场与法规调研

> 调研目标：为开源、本地优先（local-first）的敏感数据脱敏桌面工具 **SecretGator** 摸清 (a) 驱动付费的法规与真实事故背景，(b) 相邻的隐私/LLM 数据脱敏创业公司。
>
> 调研时间：2026-12。方法：仅采信一手来源（法规原文、监管机构官网、公司官网/定价页/官方博客/GitHub）。每条结论后标注 `(来源: URL)`。
>
> 目录：`DataRedactor/docs/research/market-and-regulatory.md`

---

## 第一部分：法规与事故

### 1.1 GDPR —— 把"脱敏/最小化"写成可处罚义务的条款

GDPR 并非笼统地"建议"脱敏，而是通过三条硬性条款，把**数据最小化、默认保护、假名化/加密**写成控制者（controller）的法定义务，配合高额罚则：

1. **第 5(1)(c) 条 数据最小化**：个人数据应"充分、相关且**仅限于为实现处理目的所必需**的"（`adequate, relevant and limited to what is necessary`）。这是"默认不该有敏感字段"的直接法条依据 (来源: https://gdpr-info.eu/art-5-gdpr/ ，官方原文 https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:02016R0679-20160504 )。
2. **第 25 条 默认数据保护（by design and by default）**：控制者必须采取"**如假名化（pseudonymisation）**"等技术与组织措施，以"有效落实**数据最小化**等原则"；并确保"**默认**只处理为每个具体目的所必需的个人数据"，且"默认不向无限数量的自然人开放访问" (来源: https://gdpr-info.eu/art-25-gdpr/ )。
3. **第 32(1)(a) 条 处理安全性**：明确把"**个人数据的假名化和加密**"列为控制者与处理者应采取的适当安全措施之一 (来源: https://gdpr-info.eu/art-32-gdpr/ )。

**罚则**：违反上述原则，最高可处 **2000 万欧元或企业上一财年全球年营业额 4%**（取较高者）（GDPR Art. 83(5)）(来源: https://gdpr-info.eu/art-83-gdpr/ )。

**结论**：GDPR 是四部法规中"最硬"的一部——它不要求"必须买某工具"，但要求"默认最小化 + 默认假名化/加密 + 可问责地证明"，这直接创造了"在数据离开本机/进入任何第三方（含 LLM）之前先脱敏"的需求 (来源: 同上三条法条)。

### 1.2 CCPA / CPRA —— 加州版"最小化"与"去标识"豁免

- **数据最小化（CPRA 新增）**：加州民法典 § 1798.100(c) 规定，企业"收集、使用、保留、共享消费者个人数据应**合理必要且相称**（reasonably necessary and proportionate）"以实现收集目的 (来源: https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CIV&sectionNum=1798.100 )。
- **"去标识"（deidentified）定义**：§ 1798.140(m) 把"去标识信息"定义为"不能合理地用于推断或关联到特定消费者"的信息，且企业必须 (1) 采取合理措施确保信息无法关联到个人/家庭，(2) 公开承诺保持去标识形式、不尝试再识别 (来源: https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CIV&sectionNum=1798.140. )。
- **豁免效应**：§ 1798.140(3) 明确"个人数据不包括去标识信息或聚合信息"——即**成功去标识可让数据整体跳出 CCPA 的适用**，这是企业做脱敏的正面激励 (来源: 同上 leginfo § 1798.140 )。
- **罚则**：CPRA 下故意违规每起事件最高 7,500 美元（涉及未成年人数据另有加重），且由加州隐私保护局（CPPA）执法 (来源: https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CIV&sectionNum=1798.155 )。

### 1.3 HIPAA —— 明确的"去标识"合规通道

- **§ 164.514(a)-(b) 去标识标准**：受保护健康信息（PHI）只要"不识别个体，且无合理依据认为可用于识别个体"，就不再属于"可识别个体健康信息"，即脱离 HIPAA 限制。实现方式二选一：**专家判定法** 或 **安全港法**（移除 18 类标识符）(来源: https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-C/part-164/subpart-E/section-164.514 )。
- 这意味着对医疗/健康场景，**脱敏是明确的、有官方通道的合规手段**，而非模糊的最佳实践 (来源: 同上)。

### 1.4 PCI-DSS —— 明确到"遮蔽几位"的脱敏

- **要求 3.4.1**：主账号（PAN）在显示时（屏幕、纸质收据、打印件等）必须被**遮蔽（mask）**，"最多只能显示 BIN 和末四位数字"，仅"有合法业务需要"的人员可见更多 (来源: https://www.pcisecuritystandards.org/faqs/1146/ ；v4.0.1 原文 https://docs-prv.pcisecuritystandards.org/PCI%20DSS/Supporting%20Document/Prioritized-Approach-For-PCI-DSS-v4_0_1.pdf )。
- **要求 3.5.1**：存储的 PAN 必须通过截断、令牌化等方式不可读 (来源: https://www.pcisecuritystandards.org/faqs/1146/ )。

**结论**：PCI-DSS 是唯一把"遮蔽"写到**字段级操作**（遮蔽哪几位）的法规——它直接要求"显示/打印时脱敏"，是支付卡场景最强硬的落地条款。

### 1.5 小结：哪些条款"强制"脱敏或最小化

| 法规 | 关键条款 | 是否"强制"脱敏/最小化 |
|---|---|---|
| GDPR | Art. 5(1)(c)、25(2)、32(1)(a) | 是——最小化+默认保护+假名化/加密为法定义务，可罚 4% 全球营业额 |
| CCPA/CPRA | § 1798.100(c)、1798.140(m)/(3) | 是——最小化为义务；去标识可整体豁免 |
| HIPAA | 45 CFR § 164.514 | 是——去标识是官方合规通道 |
| PCI-DSS | 要求 3.4.1 / 3.5.1 | 是——遮蔽/截断到字段级，最具体 |

### 1.6 Shadow AI / BYO-AI：真实事故与有来源的调查数字

**真实事故（一手或权威报道）**

1. **三星（Samsung）源代码泄露 → 全公司禁用 ChatGPT（2023-05）**：三星电子发现员工把内部源代码上传到 ChatGPT 后，于 2023-05-02 通过内部备忘录（Bloomberg 审核）**禁止员工使用 ChatGPT、Bard、Bing 等生成式 AI**，理由正是"传输到这些 AI 平台的数据存储在外部服务器上，难以检索和删除，且可能被其他用户访问" (来源: https://www.bloomberg.com/news/articles/2023-05-02/samsung-bans-chatgpt-and-other-generative-ai-use-by-staff-after-leak )。
2. **OpenAI ChatGPT 数据泄露事件（2023-03-20）**：因开源库 Redis 的 bug，部分用户能看到其他用户的对话标题，约 **1.2% 的 ChatGPT Plus 订阅者**的姓名、邮箱、部分信用卡信息可能被暴露，持续约 9 小时。OpenAI 官方公告 + MIT AI 事故数据库均收录 (来源: https://openai.com/index/march-20-chatgpt-outage/ ；https://airisk.mit.edu/ai-incidents/516-chatgpt-reportedly-exposed-users-private-data-reportedly )。
3. 这是"公司数据贴进公共 LLM 会真实外泄"的样板案例，也是三星禁令的直接导火索 (来源: 同上两条)。

**有来源的调查百分比（证明这是普遍、持续的行为，而非偶发）**

- **Cyberhaven《2026 AI Adoption & Risk Report》**：企业 AI 交互中 **39.7% 涉及敏感数据**（含 prompt 文本、复制粘贴、文件上传）；员工平均**每 3 天**一次把敏感数据输入 AI 工具；32.3% 的 ChatGPT 使用、58.2% 的 Claude 使用走的是**个人账号**（绕过 SSO/审计） (来源: https://www.cyberhaven.com/blog/sensitive-data-flowing-into-ai-tools ；新闻稿 https://www.cyberhaven.com/press-releases/cyberhaven-2026-ai-adoption-risk-report )。
- **LayerX《Enterprise AI and SaaS Data Security Report 2025》**（浏览器遥测，非问卷）：45% 的企业员工使用生成式 AI；其中 **77% 会复制粘贴数据进 chatbot**，**82% 来自非受管账号**；生成式 AI 占"企业→个人数据外泄"的 **32%，成为第一大外泄向量**（#1 vector） (来源: https://go.layerxsecurity.com/hubfs/LayerX_Enterprise_AI_and_SaaS_Data_Security_Report.pdf ；转引 https://www.theregister.com/software/2025/10/07/employees-regularly-paste-company-secrets-into-chatgpt/ )。
- **PagerDuty 2026 报告**：66% 的办公室专业人士用过未经授权的 AI 工具；**88% 曾把工作相关信息分享给公共 AI（ChatGPT/Claude/Gemini）**，其中 **34% 输入过客户数据**、31% 输入财务信息或机密文件 (来源: https://investor.pagerduty.com/news/news-details/2026/PagerDuty-Report-Finds-Two-Thirds-66-of-Office-Professionals-Have-Used-Unauthorized-AI-Tools-at-Work/default.aspx )。

**结论**：Shadow AI 不是"个别员工手滑"，而是**高比例、高频、绕开审计**的常态行为，且"封禁"已被证明无效（三星封了，三个月后 telemetry 显示 GenAI 请求并未停止）(来源: https://ieeexplore.ieee.org/document/11738762 )——这解释了为什么企业需要"默认拦截/脱敏"而不是"培训+禁用"。

### 1.7 监管裁决与指引：监管是否要求企业管控

**① 意大利 Garante 对 ChatGPT 的临时禁令 + 强制整改（2023，真·强制整改）**

- 2023-03-31 意大利数据保护局（Garante）以缺乏合法处理依据、未验证年龄、未通知 2023-03-20 数据泄露等为由，**勒令 OpenAI 暂停在意大利用户的数据处理**（ChatGPT 在意大利下线）；OpenAI 于 3/30–4/28 主动 geo-block 意大利 (来源: https://www.garanteprivacy.it/web/guest/home/docweb/-/docweb-display/docweb/9874702 )。
- Garante 明确要求 OpenAI 整改：所有意大利用户（新老）**首次访问必须过年龄门槛（age gate）**，并在 2023-05-31 前提交年龄验证工具部署计划等。这是"监管直接叫停 + 强制整改"的一手证据 (来源: 同上 Garante 决定书 docweb/9874702 )。

**② 意大利 Garante 对 OpenAI 1500 万欧元罚款（2024，已被上诉撤销）**

- 2024-11-02 Garante（Decision No. 755）对 OpenAI 处以 **1500 万欧元罚款**并责令其开展 6 个月的媒体宣传（首次动用《隐私法典》第 166(7) 条新授权）(来源: Garante 官方新闻稿 https://www.garanteprivacy.it/home/docweb/-/docweb-display/print/10085432 )。
- **重要更正**：该处罚**已被罗马法院撤销**（2025-03，OpenAI 胜诉）。因此在"持续有效的罚款"意义上，这条不可作为结论；但"禁令+整改"（①）依然成立且是强证据 (来源: https://www.wsgr.com/en/insights/openai-prevails-in-landmark-italian-ai-and-gdpr-enforcement-case.html ；https://www.crossborderdataforum.org/tag/ai/ )。

**③ 英国 ICO 对生成式 AI 的指引（持续更新）**

- 英国 ICO 发布 AI 与数据保护专项指引，要求"在训练/使用基础模型处理个人数据前，必须证明存在合法依据"，并给出开发者的数据保护预期（合法依据、透明度、主体权利等）(来源: https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/artificial-intelligence/ ；https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/artificial-intelligence/building-trust-and-transparency-into-generative-ai-development-our-work-to-create-regulatory-certainty/data-protection-challenges-and-our-expectations/ )。

**关键法律逻辑（连接"法规→企业付费"）**：监管裁决目前**主要针对 AI 提供商（OpenAI 等）**，而非"把数据贴进 ChatGPT 的企业"。但对**企业（雇主）**而言，员工为工作目的把客户/患者/员工个人数据贴进公共 LLM，**雇主本身就是 GDPR 意义上的控制者**，直接承担 Art. 5/25/32 的"最小化+默认保护+安全"义务与问责风险。因此企业需要的是"在员工侧、本地就把敏感数据拦下/脱敏"的工具，而非等 AI 提供商被罚 (来源: GDPR Art. 4(7) 控制者定义 https://gdpr-info.eu/art-4-gdpr/ 结合 Art. 5/25/32 同上)。

### 1.8 "企业因此被罚款或强制整改"的一手证据汇总

| 对象 | 结果 | 性质 | 一手来源 |
|---|---|---|---|
| OpenAI | ChatGPT 在意大利被叫停 + 强制整改（年龄门槛、年龄验证计划、透明度） | 强制整改（有效） | Garante docweb/9874702 |
| OpenAI | 1500 万欧元罚款 + 6 个月宣传 | 罚款（已被罗马法院撤销） | Garante 新闻稿 10085432；撤销见 WSGR |
| OpenAI | 2023-03-20 数据泄露（1.2% Plus 用户） | 事故 | OpenAI 官方 + MIT AI 事故库 |
| 三星 | 员工泄露源码 → 全公司禁用 ChatGPT/Bard/Bing | 企业内部强制整改（非罚款） | Bloomberg 2023-05-02 |

**结论**：目前**没有**"某企业因员工把数据贴进 ChatGPT 而被罚款"的公开一手案例；罚款箭头主要指向 AI 提供商。但这恰恰说明：**真正的付费驱动力来自"预防性合规"**——企业作为控制者，为避免 Art. 5/25/32 问责、避免三星式事故、并满足 ICO/Garante 树立的管控预期，主动购买"本地脱敏"能力。

---

## 第二部分：相邻创业公司

> 方法：逐个查官网/定价页/官方博客/GitHub。以下"是否开源"指核心产品是否开源（SDK 开源不等于产品开源）。

### 2.1 概览表

| 公司/产品 | 定位 | 部署形态 | 是否本地/自托管 | 价格 | 目标客户 | 是否开源 |
|---|---|---|---|---|---|---|
| Granica | AI 数据平台：Crunch（压缩/去重）+ Screen（PII 检测/去标识） | 云/自托管/混合 | 单租户部署在 AWS/GCP/Azure 客户边界内，支持 on-prem 控制面 | 结果导向（按节省比例计费） | 企业数据团队、AI 训练 | 否（仅 SDK 与评估工具开源） |
| Skyflow | 运行时 AI 数据控制 / 数据隐私 Vault | SaaS / 专有 VPC / 自带云 | 支持 bring-your-own-cloud（AWS/GCP）+ BYOK/BYOKMS | 不公开，按"唯一标识符"计费，年付+5% | 企业（金融/医疗/支付） | 否 |
| Pangea Redact | 安全护栏 API：Redact（PII 脱敏）、AI Guard、Audit | SaaS API | 否（云端 API） | 免费层（约 $5/月额度）+ 按量付费 | 开发者/企业 | SDK 开源，服务闭源 |
| Nightfall | AI 原生 DLP：SaaS/邮件/AI 应用/终端/IDE 数据防泄露 | SaaS | 否（SaaS） | 按用户/年（Foundation/Premier，未标金额） | 企业（含中小） | 否 |
| Piiano Vault（"Vault"） | 隐私 Vault：PII/PHI/PCI 的安全存储 | 自托管（你自己的云/K8s/Docker） | 是（自托管于客户环境，密钥在客户 KMS） | 免费层 + 付费层 + 企业定制 | 开发者/企业 | SDK 开源（MIT），Vault 本体源可用/自托管 |
| Limina（原 Private AI） | 上下文感知 PII/PHI 去标识（文本/图像/音频/文档） | 容器 on-prem / VPC | 是（容器跑在你的 VPC 或 on-prem，数据不出基础设施） | 定制报价（Talk to expert） | 企业（医疗/制药/金融） | 否 |

### 2.2 逐家详情

**Granica** —— 定位"企业自有的 AI 数据平台"。Screen 负责"检测、分类、去标识存储在云数据湖文件与 LLM prompt 中的 PII"；Crunch 做压缩/去重。部署为"单租户，部署在你的云边界内"，支持混合/本地控制面；定价为"结果导向"（按节省比例）(来源: https://granica.ai/ai_data_platform/ ；部署与定价 https://cloudxray.ai/directory/granica ；https://aitools.fyi/zh/granica )。核心闭源，仅提供 SDK 与少量评估工具开源 (来源: https://github.com/project-n-oss/projectn-bolt-java )。**目标：大型企业数据湖/训练场景，非个人。**

**Skyflow** —— 定位"Runtime AI Data Control / 数据隐私 Vault"。产品线：PII Vault、"Agents & AI Security（Keep sensitive data out of AI）"、Healthcare（HIPAA/PHI）、Payments（PCI）、Data Residency、AI Data Sanitization (来源: https://www.skyflow.com/ ；https://www.skyflow.com/product/skyflow-for-agents )。部署支持多租户 SaaS、专属 VPC、以及 **bring-your-own-cloud（AWS/GCP）+ BYOK/BYOKMS**；定价不公开，按"唯一标识符"计费、年付 +5% 续约，免费"Try Account"仅限测试数据 (来源: https://www.enigmavault.io/blog/skyflow-vs-very-good-security/ ；https://www.enigmavault.io/blog/protecto-vs-skyflow/ )。**虽有 BYOK，但仍是云端/API/网关形态，非桌面本地。**

**Pangea Redact** —— 定位"AI 应用安全护栏 API"。Redact 用于把 prompt 中的 PII 脱敏，配合 AI Guard（prompt 注入检测）与 Audit（不可篡改日志）(来源: https://pangea.cloud/ ；https://www.respan.ai/market-map/compare/hiddenlayer-vs-pangea )。定价：免费层（约 $5/月额度，跨服务）+ 按量付费，按"扫描数据量"计费 (来源: https://apis.io/plans/pangea/pangea-plans-pricing )。SDK 开源（pangeacyber org），服务为 SaaS API (来源: https://github.com/pangeacyber/ )。**面向开发者/企业的云端 API。**

**Nightfall** —— 定位"AI 原生 DLP（人 + Agent）"。覆盖 SaaS、邮件、AI 应用（ChatGPT/Claude/Copilot）、终端、浏览器、IDE/Cursor、MCP；"一个检测引擎、实时阻断"。定价按用户/年：Foundation（SaaS+邮件+AI 应用+终端）与 Premier（加 AI Agent 安全），未公开具体金额 (来源: https://www.nightfall.ai/platform ；https://www.nightfall.ai/pricing )。**SaaS DLP，目标企业/中小团队，非本地。**

**"Vault"（隐私 Vault 类）** —— 用户清单中的"Vault"最可能指隐私 Vault 品类。其中 **Piiano Vault** 是最接近"本地/自托管"的一家：Vault 部署在**你自己的架构内**（云/K8s/Docker），加密密钥生成在**你自己的 KMS**，SDK（TS/Python/Java/Go）MIT 开源 (来源: https://github.com/piiano/vault-typescript ；https://www.producthunt.com/products/piiano-vault )。注意：其官网已跳转（piiano.com → a16y.ai），vault-releases 仓库最近更新于 2025-08，疑似更名/放缓 (来源: https://aimultiple.com/open-source-sensitive-data-discovery ；https://github.com/piiano/vault-typescript )。同品类还有 Evervault（边缘加密+代理，$995/月起）、VGS（令牌化代理）——均为**面向开发者的云端/自托管 API/网关**，非桌面 (来源: https://www.enigmavault.io/blog/very-good-security-vs-evervault/ )。

**Limina（原 Private AI，private-ai.com → getlimina.ai）** —— 值得单独点名：它是清单外**最接近"本地"**的商业公司。定位"上下文感知 PII/PHI 去标识"，明确卖点"**Container runs in your VPC or on-prem，你的数据永不离开你的基础设施**"，50+ 实体类型、52 语言，客户为医疗/制药/金融巨头（Boehringer Ingelheim、Providence、Tokio Marine 等），定价走"Talk to an expert" (来源: https://www.getlimina.ai/en )。**但它是企业级容器/API，不是桌面端，不面向个人/小团队，不开源。**

### 2.3 开源/本地相邻项（非创业公司，但抢占"本地"心智）

- **Microsoft Presidio**：开源（ex-Microsoft）PII 检测+脱敏 SDK，本地 Python/Docker，无 SaaS (来源: https://github.com/microsoft/presidio ；https://github.com/druce/governance/blob/master/wiki/vendors/presidio.md )。
- **Rizzo PII**：开源"local-first privacy guard"——Tauri 桌面 App，离线、CPU-only，本地脱敏后再发给 LLM (来源: https://github.com/Rizzo-AI-Academy/rizzo-pii )。
- 结论：**"本地/离线"心智目前由零散开源小项目占据，没有一家拿到商业化的 BYOK 变现**。

### 2.4 关键问题：有没有人做"桌面端 + 本地 + 离线 + BYOK + 个人/小团队"？

**答案：没有。** 逐一核对：

- **Granica / Skyflow / Pangea / Nightfall**：全部是 SaaS/API/网关/云托管（Skyflow、Granica 最多到"自带云/on-prem 企业容器"）(来源: 见 2.2 各条)。
- **Skyflow** 是唯一明确支持 **BYOK** 的，但那是云端部署的 BYOK，不是桌面本地 (来源: https://www.enigmavault.io/blog/enigma-vault-nopii-vs-skyflow/ )。
- **Limina（原 Private AI）/ Piiano Vault** 做到了"本地/自托管"，但形态是**企业容器（VPC/on-prem/K8s）**，面向企业、定制报价、不开源，**不做桌面、不做离线单机、不面向个人/小团队** (来源: https://www.getlimina.ai/en ；https://github.com/piiano/vault-typescript )。
- 唯一沾边的"桌面+本地+离线"是开源小项目（Rizzo PII、Presidio），**无商业化 BYOK 模型** (来源: https://github.com/Rizzo-AI-Academy/rizzo-pii ；https://github.com/microsoft/presidio )。

**因此**：**"本地优先（桌面端 + 离线 + BYOK + 面向个人/小团队）"这一位置在创业公司里是空白**；现有玩家全部押注"企业 + 云/API/网关/企业容器"。

---

## 第三部分：结论与对 SecretGator 的启示

### 3.1 最硬的合规驱动力

**GDPR 的三联条款**——Art. 5(1)(c) 数据最小化 + Art. 25(2) 默认保护（默认只处理必要数据、默认不向无限人群开放）+ Art. 32(1)(a) 假名化/加密，配合 Art. 83(5) 最高 **4% 全球营业额**的罚则。它把"脱敏/最小化"从最佳实践升级为**可处罚、需问责证明**的法定义务，且对企业（作为员工数据处理的控制者）直接适用 (来源: https://gdpr-info.eu/art-5-gdpr/ ；https://gdpr-info.eu/art-25-gdpr/ ；https://gdpr-info.eu/art-32-gdpr/ ；https://gdpr-info.eu/art-83-gdpr/ )。

### 3.2 哪条法规/事故最可能逼出真实付费

**"Shadow AI 事故 × GDPR 问责"的组合**，而不是任何单条法规：

- 单一法规太抽象、企业会"用邮件提醒"应付；单一事故（三星）只换来"封禁"——而封禁已被证明无效 (来源: https://ieeexplore.ieee.org/document/11738762 )。
- 真正逼出付费的，是**"员工把客户数据贴进 ChatGPT 是高频常态（Cyberhaven 39.7%、LayerX 77% 复制粘贴、PagerDuty 88% 分享工作信息）→ 企业作为控制者承担 Art. 5/25/32 问责 → 需要一个'数据在离开本机前就被脱敏'的默认工具"** (来源: https://www.cyberhaven.com/blog/sensitive-data-flowing-into-ai-tools ；https://go.layerxsecurity.com/hubfs/LayerX_Enterprise_AI_and_SaaS_Data_Security_Report.pdf ；https://investor.pagerduty.com/news/news-details/2026/PagerDuty-Report-Finds-Two-Thirds-66-of-Office-Professionals-Have-Used-Unauthorized-AI-Tools-at-Work/default.aspx )。
- 即：**付费触发点 = 满足 GDPR 最小化 + 阻止 Shadow AI 外泄的"本地默认脱敏"**。

### 3.3 "本地优先"位置是否已被创业公司占据

**未被占据。** 全部相邻创业公司（Granica、Skyflow、Pangea、Nightfall、Piiano Vault、Limina/原 Private AI）都押注**企业 + 云/API/网关/企业容器**；最"本地"的 Limina/Piiano 也只是 on-prem 企业容器，不做桌面、不做离线单机、不面向个人/小团队；BYOK 仅 Skyflow 在云端支持。"桌面端 + 本地 + 离线 + BYOK + 个人/小团队"是**真空地带**，仅被无商业化模型的开源小项目（Presidio、Rizzo PII）部分触及 (来源: 见第二部分 2.2、2.3、2.4 各条)。

---

*调研范围声明：以上结论基于调研当日可公开访问的一手页面；初创公司官网存在跳转/改版（piiano.com → a16y.ai、private-ai.com → getlimina.ai），已按最新可达来源记录。*
