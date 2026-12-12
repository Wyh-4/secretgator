/** Contract-driven constants and the demo payload. */

export const APP_NAME = 'SecretGator';
export const APP_TAGLINE = 'LOCAL · OFFLINE';

/** §1.2 browser fallback when the Electron bridge is absent. */
export const DEFAULT_DEV_API = 'http://127.0.0.1:8765';
export const DEFAULT_DEV_TOKEN = 'dev-local-token';

/** §4 health polling: every 5s, exponential backoff capped at 30s. */
export const HEALTH_POLL_INTERVAL_MS = 5000;
export const HEALTH_MAX_BACKOFF_MS = 30000;
export const HEALTH_REQUEST_TIMEOUT_MS = 4000;

/** §2.2 fallback when health has not answered yet. */
export const FALLBACK_MAX_TEXT_LENGTH = 200000;

export const TOAST_DURATION_MS = 4200;

export interface EntityMeta {
  label: string;
  color: string;
  background: string;
  border: string;
}

/** One colour per entity type; used by <mark> highlights and mapping chips. */
export const ENTITY_META: Record<string, EntityMeta> = {
  API_KEY: {
    label: 'API 密钥',
    color: '#f87171',
    background: 'rgba(248, 113, 113, 0.14)',
    border: 'rgba(248, 113, 113, 0.45)',
  },
  PRIVATE_KEY: {
    label: '私钥',
    color: '#fb7185',
    background: 'rgba(251, 113, 133, 0.14)',
    border: 'rgba(251, 113, 133, 0.45)',
  },
  JWT: {
    label: 'JWT 令牌',
    color: '#fbbf24',
    background: 'rgba(251, 191, 36, 0.13)',
    border: 'rgba(251, 191, 36, 0.42)',
  },
  IP_ADDRESS: {
    label: 'IP 地址',
    color: '#22d3ee',
    background: 'rgba(34, 211, 238, 0.13)',
    border: 'rgba(34, 211, 238, 0.42)',
  },
  EMAIL: {
    label: '邮箱',
    color: '#a78bfa',
    background: 'rgba(167, 139, 250, 0.14)',
    border: 'rgba(167, 139, 250, 0.42)',
  },
  PHONE_NUMBER: {
    label: '手机号',
    color: '#34d399',
    background: 'rgba(52, 211, 153, 0.13)',
    border: 'rgba(52, 211, 153, 0.42)',
  },
  WECHAT: {
    label: '微信',
    color: '#2dd4bf',
    background: 'rgba(45, 212, 191, 0.13)',
    border: 'rgba(45, 212, 191, 0.42)',
  },
  QQ: {
    label: 'QQ',
    color: '#5eead4',
    background: 'rgba(94, 234, 212, 0.12)',
    border: 'rgba(94, 234, 212, 0.4)',
  },
  BIRTH_DATE: {
    label: '出生日期',
    color: '#fda4af',
    background: 'rgba(253, 164, 175, 0.13)',
    border: 'rgba(253, 164, 175, 0.42)',
  },
  AGE: {
    label: '年龄',
    color: '#fca5a5',
    background: 'rgba(252, 165, 165, 0.12)',
    border: 'rgba(252, 165, 165, 0.4)',
  },
  CERTIFICATE: {
    label: '证书编号',
    color: '#facc15',
    background: 'rgba(250, 204, 21, 0.12)',
    border: 'rgba(250, 204, 21, 0.4)',
  },
  STUDENT_ID: {
    label: '学号/工号',
    color: '#93c5fd',
    background: 'rgba(147, 197, 253, 0.12)',
    border: 'rgba(147, 197, 253, 0.4)',
  },
  MAJOR: {
    label: '专业',
    color: '#67e8f9',
    background: 'rgba(103, 232, 249, 0.12)',
    border: 'rgba(103, 232, 249, 0.4)',
  },
  ID_CARD: {
    label: '身份证',
    color: '#f472b6',
    background: 'rgba(244, 114, 182, 0.13)',
    border: 'rgba(244, 114, 182, 0.42)',
  },
  BANK_CARD: {
    label: '银行卡',
    color: '#eab308',
    background: 'rgba(234, 179, 8, 0.12)',
    border: 'rgba(234, 179, 8, 0.4)',
  },
  CONNECTION_STRING: {
    label: '连接串',
    color: '#fb923c',
    background: 'rgba(251, 146, 60, 0.13)',
    border: 'rgba(251, 146, 60, 0.42)',
  },
  MAC_ADDRESS: {
    label: 'MAC 地址',
    color: '#60a5fa',
    background: 'rgba(96, 165, 250, 0.13)',
    border: 'rgba(96, 165, 250, 0.42)',
  },
  INTERNAL_HOST: {
    label: '内网主机',
    color: '#38bdf8',
    background: 'rgba(56, 189, 248, 0.12)',
    border: 'rgba(56, 189, 248, 0.4)',
  },
  PERSON: {
    label: '人名',
    color: '#c084fc',
    background: 'rgba(192, 132, 252, 0.13)',
    border: 'rgba(192, 132, 252, 0.42)',
  },
  ORGANIZATION: {
    label: '机构',
    color: '#a3e635',
    background: 'rgba(163, 230, 53, 0.11)',
    border: 'rgba(163, 230, 53, 0.38)',
  },
  LOCATION: {
    label: '地址',
    color: '#2dd4bf',
    background: 'rgba(45, 212, 191, 0.12)',
    border: 'rgba(45, 212, 191, 0.4)',
  },
};

export const DEFAULT_ENTITY_META: EntityMeta = {
  label: '敏感信息',
  color: '#8b98a5',
  background: 'rgba(139, 152, 165, 0.14)',
  border: 'rgba(139, 152, 165, 0.4)',
};

export const KEY_SOURCE_LABEL: Record<string, string> = {
  file: '本机配置文件',
  env: '环境变量',
  none: '未配置',
};

/**
 * Demo text. It deliberately mixes real secrets with look-alike strings
 * (versions, timestamps, coordinates) that the backend must NOT redact.
 */
export const SAMPLE_TEXT = `[2024-06-18 09:12:33] ERROR api-gateway · upstream request failed
trace_id=e3f1a2b4c5d6d7e8
api_key=sk-live-sample-placeholder-0000
authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c

upstream=postgresql://root:S3cretPass@db-prod-01.corp:5432/orders
client_ip=10.24.8.117 mac=00:1A:2B:3C:4D:5E

联系人：张伟  手机：13812345678  邮箱：zhangwei@example.com
身份证：11010519491231002X  银行卡：6222020200112230
公司名称：上海云枢信息技术有限公司
地址：上海市浦东新区张江路88号

以下形态不应被误判为敏感信息：
version v1.2.3  time 09:12:33  date 2024-01-02  coord 39.9042,116.4074
订单号 202406180001 时间戳 1718661153`;
