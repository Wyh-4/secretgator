# 三大云厂商托管 PII 检测/脱敏服务竞品调研

> 调研对象：AWS Amazon Comprehend Detect PII、Google Cloud Sensitive Data Protection（原 Cloud DLP）、Microsoft Azure AI Language PII detection。
> 调研目标：为本地优先（local-first）的敏感数据脱敏桌面工具 **SecretGator** 摸清云厂商托管服务的真实能力边界，尤其是「数据必须发到云端」这一限制的硬度。
> 数据采集时间：2026-12。所有结论仅引用厂商官方文档、官方定价页、官方产品页（一手来源）。

---

## 0. 结论速览（TL;DR）

| 维度 | AWS Comprehend Detect PII | Google Cloud DLP / Sensitive Data Protection | Azure AI Language PII detection |
|---|---|---|---|
| 实体类型数量 | 36（22 通用 + 14 国别） | 150+ 内置 infoType 检测器 | 100+ 实体类别（按国家/地区细分） |
| 中文支持 | ❌ 不支持（仅英/西） | ✅ 支持（简/繁） | ✅ 支持（简/繁/粤） |
| 本地/离线部署 | ❌ 纯云 API | ❌ 纯云 API | ⚠️ 可选 Docker 容器，含「断网容器」（需昂贵承诺计划） |
| 定价口径 | 每 100 字符为 1 单位 | 按处理字节数（每 GiB） | 每 1,000 字符为 1 文本记录 |
| 数据必须上传云 | ✅ 是 | ✅ 是 | 默认是；容器模式数据不出机器 |
| 自定义规则 | ❌ PII 实体集固定（自定义实体识别是另一功能） | ✅ 自定义 infoType（字典/正则/上下文词） | ⚠️ 实体类别固定，但可选返回类别 |

---

## 1. AWS Amazon Comprehend Detect PII

### 1.1 实体类型数量与种类

AWS 官方「Responsible AI 服务卡」明确说明：Detect PII 覆盖**固定的 22 个通用 + 14 个国别 PII 实体类型**，合计 36 类。

> "Detect PII covers a fixed set of 22 universal and 14 country-specific PII entity types."
> (来源: https://docs.aws.amazon.com/pdfs/ai/responsible-ai/comprehend-detectpii/comprehend-detectpii.pdf)

- **通用类型（22 个）**：ADDRESS、AGE、AWS_ACCESS_KEY、AWS_SECRET_KEY、CREDIT_DEBIT_CVV、CREDIT_DEBIT_EXPIRY、CREDIT_DEBIT_NUMBER、DATE_TIME、DRIVER_ID、EMAIL、INTERNATIONAL_BANK_ACCOUNT_NUMBER、IP_ADDRESS、LICENSE_PLATE、MAC_ADDRESS、NAME、PASSWORD、PHONE、PIN、SWIFT_CODE、URL、USERNAME、VEHICLE_IDENTIFICATION_NUMBER。
- **国别类型（14 个）**：加拿大（CA_HEALTH_NUMBER、CA_SOCIAL_INSURANCE_NUMBER）、印度（IN_AADHAAR、IN_NREGA、IN_PERMANENT_ACCOUNT_NUMBER、IN_VOTER_NUMBER）、英国（UK_NATIONAL_HEALTH_SERVICE_NUMBER、UK_NATIONAL_INSURANCE_NUMBER、UK_UNIQUE_TAXPAYER_REFERENCE_NUMBER）、美国（BANK_ACCOUNT_NUMBER、BANK_ROUTING、PASSPORT_NUMBER、US_INDIVIDUAL_TAX_IDENTIFICATION_NUMBER、SSN）。
  (来源: https://docs.aws.amazon.com/comprehend/latest/dg/how-pii.html)

### 1.2 语言支持（中文支持程度）

**Detect PII 仅支持英语和西班牙语，不支持中文。** 官方语言支持表明确列出：

> "Detecting PII entities | English and Spanish."

Comprehend 整体支持 12 种语言（含简体中文 zh、繁体中文 zh-TW），但中文只用于「实体识别/关键短语/情感」等功能，**不用于 PII 检测**。
(来源: https://docs.aws.amazon.com/comprehend/latest/dg/supported-languages.html)

### 1.3 部署形态

纯云托管服务，只能通过 AWS 控制台或 API 调用，**无本地/离线部署选项**。文档将其描述为「fully managed service」：实时分析单文档（≤100 KB UTF-8 文本）或对文档集合启动异步批处理任务。
(来源: https://docs.aws.amazon.com/comprehend/latest/dg/what-is.html 、 https://docs.aws.amazon.com/comprehend/latest/dg/how-pii.html)

### 1.4 定价模式（具体数字）

按**每 100 字符 = 1 单位**计费，**每请求最低 3 单位（300 字符）**。美国东部（弗吉尼亚北部）区域四个阶梯价：

| API | 第一阶梯 | 第二阶梯 | 第三阶梯 | 第四阶梯 |
|---|---|---|---|---|
| **Detect PII**（检测+可脱敏，DetectPiiEntities） | $0.0001/单位 | $0.00005 | $0.000025 | $0.000005 |
| **Contains PII**（仅布尔判断，ContainsPiiEntities） | $0.000002/单位 | $0.000001 | $0.0000005 | $0.0000001 |

换算：Detect PII ≈ **$0.001 / 1000 字符**（第一阶梯，即 $1 / 100 万字符）；Contains PII ≈ $0.00002 / 1000 字符。
(来源: https://aws.amazon.com/comprehend/pricing/ )

### 1.5 数据驻留/跨境

文本必须提交到 Comprehend 的区域端点（云 API）。Comprehend 无本地执行选项，数据必然离开调用方机器进入 AWS。
(来源: https://docs.aws.amazon.com/comprehend/latest/dg/what-is.html)

### 1.6 定制规则

**PII 实体集是固定的，无法为 PII 检测添加自定义实体类型。** Comprehend 另有「Custom entity recognition」功能可训练自定义实体模型，但那是独立功能，且支持语言（德语/英语/西班牙语/法语/意大利语/葡萄牙语）**不含中文**，与 PII 检测不互通。
(来源: https://docs.aws.amazon.com/comprehend/latest/dg/supported-languages.html 、 https://docs.aws.amazon.com/comprehend/latest/dg/custom-entity-recognition.html)

---

## 2. Google Cloud Sensitive Data Protection（原 Cloud DLP）

### 2.1 实体类型数量与种类

官方产品页：「**超过 150 个内置 infoType 检测器**」，覆盖全球通用类型 + 各国家/地区专用类型（含中国居民身份证号、护照、驾驶证等）。

> "Choose from over 150 predefined detectors or add your own types..."
> (来源: https://cloud.google.com/security/products/dlp)

完整内置 infoType 参考表见官方文档：https://cloud.google.com/sensitive-data-protection/docs/infotypes-reference

### 2.2 语言支持（中文支持程度）

官方概念文档明确语言策略：**国别专用 infoType 支持英文 + 对应国家语言；大多数全球 infoType 支持多语言**。中文（简/繁）被支持——例如中国居民身份证、中国护照等 infoType 直接按中文语境检测。

> "Country-specific infoTypes support English and the respective country's language. Most global infoTypes work in multiple languages."
> (来源: https://cloud.google.com/sensitive-data-protection/docs/concepts-infotypes)

### 2.3 部署形态

纯云 API（`content.inspect` / `content.deidentify` 等方法），数据需提交到 Google Cloud 的 DLP 服务。**不提供本地/离线运行模式**。
(来源: https://cloud.google.com/sensitive-data-protection/docs/concepts-infotypes 、 https://cloud.google.com/sensitive-data-protection/pricing)

### 2.4 定价模式（具体数字）

按**处理字节数**计费（不是按字符/文档）。官方定价页三大部分（检查、转换、发现）：

**内容方法（content methods，即 API 直传文本）定价**：
- **内容检查（inspection）**：每账户**每月首个 1 GiB 免费**；随后 **$3.00 / GiB**（1 GiB–1 TiB 区间），超过 1 TiB 降至 **$2.00 / GiB**。
- **内容转换/去标识化（transformation / de-identification）**：**$2.00 / GiB 起**，随用量阶梯下降（低至 $1.00 / GiB）。
- **每请求最低计费 1 KB**。

> "Content inspection method pricing ... $3.00 / 1 gibibyte ... $2.00 / 1 gibibyte"
> (来源: https://cloud.google.com/sensitive-data-protection/pricing)

粗略换算（文本按约 1–3 字节/字符估算）：$3/GiB ≈ 每 1000 字符约 $0.000003–0.000009，文本场景下单价显著低于按字符计费的 AWS 与 Azure。

### 2.5 数据驻留/跨境

数据必须提交到 Google Cloud DLP API 处理，调用方数据离开本地进入 Google Cloud。
(来源: https://cloud.google.com/sensitive-data-protection/docs/concepts-infotypes)

### 2.6 定制规则

**支持自定义 infoType**：可用字典、正则表达式（Regex）、上下文「热词」（hotword rules / likelihood）定义检测器，还能用排除规则与阈值调优。
(来源: https://cloud.google.com/sensitive-data-protection/docs/creating-custom-infotypes)

---

## 3. Microsoft Azure AI Language PII detection

### 3.1 实体类型数量与种类

**100+ 实体类别**，按「个人 / 金融 / 政府 / 组织 / 日期时间 / 地理位置 / Azure 相关」分组，且大量按国家/地区细分。与中文相关者包括 **China Resident Identity Card Number（`CNResidentIdentityCardNumber`）**、**Hong Kong SAR Identity Card Number（`HKIdentityCardNumber`）** 等。
(来源: https://learn.microsoft.com/en-us/azure/ai-services/language-service/personally-identifiable-information/concepts/entity-categories)

### 3.2 语言支持（中文支持程度）

**支持 70+ 种语言**，明确包含 **Chinese-Simplified（`zh-hans`，`zh` 亦接受）** 与 **Chinese-Traditional（`zh-hant`）**，是三家之中语言覆盖最广、中文支持最完整者。
(来源: https://learn.microsoft.com/en-us/azure/ai-services/language-service/personally-identifiable-information/language-support?tabs=documents)

### 3.3 部署形态

**默认是云 API**，但三家之中**唯一提供本地部署选项**：PII 检测提供 **Docker 容器**（`mcr.microsoft.com/azure-cognitive-services/textanalytics/pii`，一般可用 GA）。容器可在自有基础设施（本地/本地 K8s/AKS 等）运行；进一步支持**「断网容器（disconnected containers）」**，需申请批准并购买承诺计划后可完全离线运行。
(来源: https://learn.microsoft.com/en-us/azure/ai-services/language-service/personally-identifiable-information/how-to/use-containers 、 https://learn.microsoft.com/en-us/azure/ai-services/cognitive-services-container-support)

关键证据（数据是否离开机器）：

> "Foundry Tools containers **don't send customer data**, such as the image or text that's being analyzed, to Microsoft."

即：普通容器仍需联网上报计量（billing/telemetry），但**不上传被分析的文本**；断网容器则连计量都本地化。
(来源: https://learn.microsoft.com/en-us/azure/ai-services/language-service/personally-identifiable-information/how-to/use-containers)

### 3.4 定价模式（具体数字）

按**每 1,000 字符 = 1 文本记录**计费（官方数据限制文档：「A text record is measured as 1000 characters」）。标准（S）层按量阶梯价（美国东部）：

| 阶梯 | 单价 |
|---|---|
| ≤ 500K 记录/月 | **$1.00 / 1000 字符** |
| 500K–2.5M | $0.75 / 1000 字符 |
| 2.5M–10M | $0.30 / 1000 字符 |
| > 10M | $0.25 / 1000 字符 |

承诺层（Commitment Tier）另有 PII detection $700 / 100 万记录（≈ $0.70 / 1000 字符）。

**断网容器（disconnected containers）**：捆绑包（情感/关键短语/语言检测/NER/PII）**$33,600 / 年**，上限 1.2 亿文本记录/年。
(来源: https://azure.microsoft.com/en-us/pricing/details/language/ 、 https://learn.microsoft.com/en-us/azure/ai-services/language-service/concepts/data-limits)

### 3.5 数据驻留/跨境

默认云 API 模式下文本上传至 Azure 处理。容器模式（含断网容器）可将数据留在本地，这是唯一能真正实现「数据不离开机器」的托管选项，但代价是高价承诺计划 + 需申请批准 + 仍是微软专有容器（非开源）。
(来源: https://learn.microsoft.com/en-us/azure/ai-services/language-service/personally-identifiable-information/how-to/use-containers)

### 3.6 定制规则

实体类别**基本固定**，但可通过 `piiCategories` 参数**指定只检测/返回哪些类别**（含 `default` 开关）。不支持像 Google DLP 那样用正则/字典自定义检测器。
(来源: https://learn.microsoft.com/en-us/azure/ai-services/language-service/personally-identifiable-information/concepts/entity-categories)

---

## 4. 诚实回答：三大核心问题

### 4.1 「数据必须发到云端」这个限制有多硬？

**结论：对 AWS 与 Google，这是一堵实心墙；对 Azure，是「付费+申请后可以凿一个洞」的高门槛例外。**

可验证证据：

1. **AWS Comprehend 无任何本地/离线形态**。官方文档全程描述为「fully managed service」，通过控制台或 API 访问，输入文本（实时或 S3 批处理）必须进入 AWS 区域端点。没有任何 on-premise/container/air-gapped 部署说明。
   (来源: https://docs.aws.amazon.com/comprehend/latest/dg/what-is.html 、 https://docs.aws.amazon.com/comprehend/latest/dg/supported-languages.html)

2. **Google DLP 无本地/离线形态**。只有 `content.inspect` / `content.deidentify` 等云端 API；定价页按「发往 Google 存储系统 / 内容方法」分类，均以数据进入 Google Cloud 为前提。文档从未提供本地部署。
   (来源: https://cloud.google.com/sensitive-data-protection/pricing 、 https://cloud.google.com/sensitive-data-protection/docs/concepts-infotypes)

3. **Azure 是唯一例外，但有硬门槛**：
   - 默认云 API 仍是主流，数据上传 Azure。
   - 容器模式「不上传客户数据」，但**普通容器仍必须联网向 Azure 上报计量**（断联超时会停止服务）。
   - 真正的「断网容器（air-gapped）」需要**单独申请批准 + 购买 $33,600/年 的承诺计划**，且是微软专有闭源镜像。
   (来源: https://learn.microsoft.com/en-us/azure/ai-services/language-service/personally-identifiable-information/how-to/use-containers)

### 4.2 「本地离线、数据不离开机器」是否构成云厂商给不了的真实价值点？

**结论：构成，而且对 AWS / Google 是「绝对给不了」，对 Azure 是「技术上能、但商业上极难拿到」。** 理由：

- AWS 与 Google 三家托管服务中两家**完全没有**本地执行能力，这是产品形态层面的硬缺口，不是定价或配置问题。
- Azure 的容器/断网容器虽能本地运行，但属于**企业级闭源授权**（年费 + 审批 + 专有镜像），与「本地优先开源工具」的用户画像（个人/中小团队、免费或低价、可审计、可定制）几乎不重叠。
- 因此，**「开箱即用、数据不出机器、无需申请授权、可离线」** 是 SecretGator 可以站得住的差异化——云厂商要么完全给不了（AWS/Google），要么只以高价企业授权形式给出（Azure）。

### 4.3 各厂商定制能力的真实边界

- AWS Comprehend：PII 实体集**固定 36 类**，无法扩展；自定义实体识别（另一功能）**不支持中文**。
- Google DLP：定制能力最强——自定义 infoType（字典/正则/上下文热词）。
- Azure：实体类别固定，仅能「选择返回哪些类别」，不能自定义新规则。

---

## 5. 定价横向对比（换算到「每 1000 字符」口径）

> 注意：三家计费单位不同（AWS 100 字符单位、Google 按 GiB 字节、Azure 1000 字符记录），以下换算含估算，仅作量级参考。

| 服务 | 检测单价（量级，最低阶梯） | 备注 |
|---|---|---|
| AWS Comprehend Detect PII | ≈ $0.001 / 1000 字符 | 每请求最低 3 单位（300 字符） |
| AWS Comprehend Contains PII | ≈ $0.00002 / 1000 字符 | 仅布尔，最便宜 |
| Google DLP 内容检查 | ≈ $0.000003–0.000009 / 1000 字符 | 按 GiB 计费，文本场景最便宜；首 1 GiB/月免费 |
| Google DLP 内容去标识化 | ≈ 略高于检查（$2/GiB 起） | 首 1 GiB/月免费 |
| Azure AI Language PII | ≈ $1.00 / 1000 字符 | 阶梯降至 $0.25；文本场景最贵 |

- **Google 按字节计费**使其在大批量文本脱敏上单价最低；**Azure 按千字符记录计费**最贵（且最低 1 记录起算）；**AWS 居中**。
- 但三者都是**按量持续付费**，无「一次性买断/本地无限使用」模式——这正是本地工具的定价结构差异点。

---

## 6. 附：一手来源清单

- AWS AI 服务卡（PII 实体固定 36 类）：https://docs.aws.amazon.com/pdfs/ai/responsible-ai/comprehend-detectpii/comprehend-detectpii.pdf
- AWS Comprehend PII 实体类型：https://docs.aws.amazon.com/comprehend/latest/dg/how-pii.html
- AWS Comprehend 语言支持：https://docs.aws.amazon.com/comprehend/latest/dg/supported-languages.html
- AWS Comprehend 定价：https://aws.amazon.com/comprehend/pricing/
- AWS Comprehend 概述：https://docs.aws.amazon.com/comprehend/latest/dg/what-is.html
- Google DLP 产品页（150+ 检测器）：https://cloud.google.com/security/products/dlp
- Google DLP infoType 参考：https://cloud.google.com/sensitive-data-protection/docs/infotypes-reference
- Google DLP infoType 概念（语言支持）：https://cloud.google.com/sensitive-data-protection/docs/concepts-infotypes
- Google DLP 定价：https://cloud.google.com/sensitive-data-protection/pricing
- Google DLP 自定义 infoType：https://cloud.google.com/sensitive-data-protection/docs/creating-custom-infotypes
- Azure PII 实体类别：https://learn.microsoft.com/en-us/azure/ai-services/language-service/personally-identifiable-information/concepts/entity-categories
- Azure PII 语言支持：https://learn.microsoft.com/en-us/azure/ai-services/language-service/personally-identifiable-information/language-support
- Azure PII 容器部署：https://learn.microsoft.com/en-us/azure/ai-services/language-service/personally-identifiable-information/how-to/use-containers
- Azure AI 容器（断网容器）总览：https://learn.microsoft.com/en-us/azure/ai-services/cognitive-services-container-support
- Azure AI Language 定价：https://azure.microsoft.com/en-us/pricing/details/language/
- Azure 数据限制（1 记录 = 1000 字符）：https://learn.microsoft.com/en-us/azure/ai-services/language-service/concepts/data-limits
