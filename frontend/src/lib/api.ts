import { DEFAULT_DEV_API, DEFAULT_DEV_TOKEN } from './constants';
import type {
  AnalyzeEvent,
  ConfigUpdatePayload,
  ConfigView,
  ConnectionTestResult,
  HealthResponse,
  ExtractResult,
  OcrResult,
  RedactResponse,
  RuntimeConfig,
  RuntimeInfo,
} from './types';

/** A typed error whose message is always user-facing Chinese text. */
export class ApiError extends Error {
  readonly status: number;
  readonly code?: string;

  constructor(message: string, status = 0, code?: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

const UNAUTHORIZED_MESSAGE = '本地令牌校验失败，请重启 SecretGator 应用后重试。';
const NETWORK_MESSAGE = '无法连接本地引擎，请确认应用仍在运行。';

let runtimePromise: Promise<RuntimeConfig> | null = null;

function stripTrailingSlash(value: string): string {
  return value.replace(/\/+$/, '');
}

function readRuntime(runtime: RuntimeInfo | null | undefined): RuntimeConfig | null {
  if (!runtime) return null;
  if (typeof runtime.apiBase !== 'string' || !runtime.apiBase.trim()) return null;
  if (typeof runtime.token !== 'string' || !runtime.token) return null;
  return {
    apiBase: stripTrailingSlash(runtime.apiBase.trim()),
    token: runtime.token,
    version: runtime.version,
    dev: Boolean(runtime.dev),
  };
}

/**
 * Electron bridge first (production), then the §1.2 dev fallback for a plain
 * browser tab pointed at `vite dev`.
 */
async function resolveRuntime(): Promise<RuntimeConfig> {
  const bridge = typeof window !== 'undefined' ? window.secretgator : undefined;
  if (bridge) {
    let runtime: RuntimeInfo | null;
    try {
      runtime = await Promise.resolve(bridge.getRuntime());
    } catch {
      throw new ApiError('无法获取本地运行时配置，请重启 SecretGator 应用后重试。', 0, 'RUNTIME_FAILED');
    }
    // The preload resolves null until the spawned backend has completed its
    // handshake — that is a transient state, not a fatal error.
    if (!runtime) {
      throw new ApiError('本地引擎启动中…', 0, 'RUNTIME_NOT_READY');
    }
    const resolved = readRuntime(runtime);
    if (!resolved) {
      throw new ApiError('本地运行时配置不完整，请重启 SecretGator 应用后重试。', 0, 'RUNTIME_INVALID');
    }
    return resolved;
  }

  const envApi = import.meta.env.VITE_DR_DEV_API as string | undefined;
  const envToken = import.meta.env.VITE_DR_DEV_TOKEN as string | undefined;
  return {
    apiBase: stripTrailingSlash((envApi && envApi.trim()) || DEFAULT_DEV_API),
    token: (envToken && envToken.trim()) || DEFAULT_DEV_TOKEN,
    dev: true,
  };
}

/** Memoised; a rejection is not cached so a health retry can resolve again. */
export function getRuntimeConfig(): Promise<RuntimeConfig> {
  if (!runtimePromise) {
    runtimePromise = resolveRuntime().catch((error: unknown) => {
      runtimePromise = null;
      throw error;
    });
  }
  return runtimePromise;
}

async function readErrorDetail(response: Response): Promise<string | null> {
  let text = '';
  try {
    text = await response.text();
  } catch {
    return null;
  }
  if (!text) return null;
  try {
    const parsed: unknown = JSON.parse(text);
    if (parsed && typeof parsed === 'object') {
      const detail = (parsed as { detail?: unknown }).detail;
      if (typeof detail === 'string' && detail.trim()) return detail;
      if (Array.isArray(detail)) {
        const messages = detail
          .map((item) => {
            if (typeof item === 'string') return item;
            if (item && typeof item === 'object') {
              const message = (item as { msg?: unknown }).msg;
              if (typeof message === 'string') return message;
            }
            return null;
          })
          .filter((item): item is string => Boolean(item));
        if (messages.length > 0) return messages.join('；');
      }
      const message = (parsed as { message?: unknown }).message;
      if (typeof message === 'string' && message.trim()) return message;
    }
    return text.length > 300 ? `${text.slice(0, 300)}…` : text;
  } catch {
    return text.length > 300 ? `${text.slice(0, 300)}…` : text;
  }
}

interface JsonRequestOptions {
  method?: 'GET' | 'POST' | 'PUT';
  body?: unknown;
  signal?: AbortSignal;
  /** Health is the only endpoint that does not require X-DR-Token (§1.1). */
  auth?: boolean;
}

async function requestJson<T>(path: string, options: JsonRequestOptions = {}): Promise<T> {
  const runtime = await getRuntimeConfig();
  const headers = new Headers();
  if (options.body !== undefined) headers.set('Content-Type', 'application/json');
  if (options.auth !== false) headers.set('X-DR-Token', runtime.token);

  let response: Response;
  try {
    response = await fetch(`${runtime.apiBase}${path}`, {
      method: options.method ?? 'GET',
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal: options.signal,
    });
  } catch (cause) {
    if (options.signal?.aborted) throw cause;
    throw new ApiError(NETWORK_MESSAGE, 0, 'NETWORK_ERROR');
  }

  if (!response.ok) {
    if (response.status === 401) {
      throw new ApiError(UNAUTHORIZED_MESSAGE, 401, 'UNAUTHORIZED');
    }
    const detail = await readErrorDetail(response);
    throw new ApiError(detail ?? `本地引擎请求失败（HTTP ${response.status}）。`, response.status);
  }

  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiError('本地引擎返回了无法解析的数据。', response.status, 'BAD_RESPONSE');
  }
}

/** §2.1 — no token required, used by the health poller. */
export function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return requestJson<HealthResponse>('/api/health', { signal, auth: false });
}

/** §2.2 — fully offline redaction. */
export function redactText(text: string, enableNer: boolean, signal?: AbortSignal): Promise<RedactResponse> {
  return requestJson<RedactResponse>('/api/redact', {
    method: 'POST',
    body: { text, options: { enable_ner: enableNer } },
    signal,
  });
}

/** §2.6 — 上传文件（PDF / Word / TXT / Markdown），本地提取文字。 */
export function extractFile(filename: string, data: string, signal?: AbortSignal): Promise<ExtractResult> {
  return requestJson<ExtractResult>('/api/extract', {
    method: 'POST',
    body: { filename, data },
    signal,
  });
}

/** §2.5 — 粘贴图片，本地 OCR 出可编辑初稿（离线）。 */
export function ocrImage(image: string, signal?: AbortSignal): Promise<OcrResult> {
  return requestJson<OcrResult>('/api/ocr', {
    method: 'POST',
    body: { image },
    signal,
  });
}

/** §2.4 */
export function fetchConfig(signal?: AbortSignal): Promise<ConfigView> {
  return requestJson<ConfigView>('/api/config', { signal });
}

export function updateConfig(payload: ConfigUpdatePayload): Promise<ConfigView> {
  return requestJson<ConfigView>('/api/config', { method: 'PUT', body: payload });
}

export interface ConfigTestPayload {
  base_url?: string;
  model?: string;
  api_key?: string;
}

/** Tests the values currently in the drawer, falling back to saved config. */
export function testConfig(payload: ConfigTestPayload = {}): Promise<ConnectionTestResult> {
  return requestJson<ConnectionTestResult>('/api/config/test', { method: 'POST', body: payload });
}

function findSseSeparator(buffer: string): { index: number; length: number } | null {
  const lf = buffer.indexOf('\n\n');
  const crlf = buffer.indexOf('\r\n\r\n');
  if (lf === -1 && crlf === -1) return null;
  if (crlf !== -1 && (lf === -1 || crlf < lf)) return { index: crlf, length: 4 };
  return { index: lf, length: 2 };
}

/**
 * §2.3 — manual SSE parsing over fetch + ReadableStream (EventSource cannot
 * send POST bodies or custom token headers). Each event carries one `data:`
 * line, but multi-line data and comment keep-alives are tolerated.
 */
export async function streamAnalyze(options: {
  redactedText: string;
  instruction?: string;
  signal?: AbortSignal;
  onEvent: (event: AnalyzeEvent) => void;
}): Promise<void> {
  const runtime = await getRuntimeConfig();
  const instruction = options.instruction?.trim();

  let response: Response;
  try {
    response = await fetch(`${runtime.apiBase}/api/analyze`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'text/event-stream',
        'X-DR-Token': runtime.token,
      },
      body: JSON.stringify({
        redacted_text: options.redactedText,
        ...(instruction ? { instruction } : {}),
      }),
      signal: options.signal,
    });
  } catch (cause) {
    if (options.signal?.aborted) throw cause;
    throw new ApiError(NETWORK_MESSAGE, 0, 'NETWORK_ERROR');
  }

  if (!response.ok) {
    if (response.status === 401) {
      throw new ApiError(UNAUTHORIZED_MESSAGE, 401, 'UNAUTHORIZED');
    }
    const detail = await readErrorDetail(response);
    throw new ApiError(detail ?? `分析请求失败（HTTP ${response.status}）。`, response.status);
  }
  if (!response.body) {
    throw new ApiError('当前环境不支持流式响应，请更新应用后重试。', 0, 'NO_STREAM');
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';
  let terminated = false;

  const dispatch = (block: string): void => {
    if (!block.trim() || terminated) return;
    const dataLines = block
      .split(/\r?\n/)
      .filter((line) => line.startsWith('data:'))
      .map((line) => line.slice(5).replace(/^ /, ''));
    if (dataLines.length === 0) return;
    const payload = dataLines.join('\n').trim();
    if (!payload || payload === '[DONE]') return;

    let event: AnalyzeEvent;
    try {
      const parsed: unknown = JSON.parse(payload);
      if (!parsed || typeof parsed !== 'object' || typeof (parsed as { type?: unknown }).type !== 'string') {
        return;
      }
      event = parsed as AnalyzeEvent;
    } catch {
      return;
    }

    if (event.type === 'done' || event.type === 'error') terminated = true;
    options.onEvent(event);
  };

  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      let separator = findSseSeparator(buffer);
      while (separator) {
        const block = buffer.slice(0, separator.index);
        buffer = buffer.slice(separator.index + separator.length);
        dispatch(block);
        if (terminated) {
          await reader.cancel().catch(() => undefined);
          return;
        }
        separator = findSseSeparator(buffer);
      }
    }

    buffer += decoder.decode();
    if (buffer.trim()) dispatch(buffer);
  } finally {
    try {
      reader.releaseLock();
    } catch {
      // The stream was already cancelled; nothing to release.
    }
  }

  if (!terminated) {
    throw new ApiError('分析连接意外中断，请重试。', 0, 'STREAM_INTERRUPTED');
  }
}
