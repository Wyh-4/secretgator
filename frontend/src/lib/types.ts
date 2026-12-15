/**
 * Shared types mirroring docs/CONTRACT.md (sections 1, 2 and 4).
 * Everything the UI receives from the local engine is described here.
 */

export type EntityType =
  | 'API_KEY'
  | 'PRIVATE_KEY'
  | 'JWT'
  | 'IP_ADDRESS'
  | 'EMAIL'
  | 'PHONE_NUMBER'
  | 'ID_CARD'
  | 'BANK_CARD'
  | 'CONNECTION_STRING'
  | 'MAC_ADDRESS'
  | 'INTERNAL_HOST'
  | 'PERSON'
  | 'ORGANIZATION'
  | 'LOCATION';

/** GET /api/health */
export interface HealthResponse {
  status: string;
  version: string;
  mode: string;
  ner: string;
  encryption: string;
  max_text_length: number;
}

/** One distinct entity in the placeholder mapping table. */
export interface Entity {
  type: string;
  original: string;
  placeholder: string;
  occurrences: number;
}

/** A slice of `redacted_text`, [start, end). Never located by string search. */
export interface RedactSpan {
  start: number;
  end: number;
  type: string;
  placeholder: string;
  original: string;
}

export interface RedactStats {
  total: number;
  by_type: Record<string, number>;
  elapsed_ms: number;
  text_length: number;
}

/** POST /api/redact */
export interface RedactResponse {
  redacted_text: string;
  entities: Entity[];
  spans: RedactSpan[];
  stats: RedactStats;
}

/** POST /api/config/test */
export interface ConnectionTestResult {
  ok: boolean;
  message: string;
  latency_ms?: number;
}

/** GET /api/config — never contains the plaintext key. */
export interface ConfigView {
  base_url: string;
  model: string;
  has_api_key: boolean;
  key_hint?: string;
  key_source: 'file' | 'env' | 'none' | string;
  encrypted: boolean;
}

/** PUT /api/config */
export interface ConfigUpdatePayload {
  base_url?: string;
  model?: string;
  api_key?: string;
  clear_api_key?: boolean;
}

/** Runtime handed over by the Electron preload bridge. */
export interface RuntimeInfo {
  apiBase: string;
  token: string;
  version?: string;
  dev?: boolean;
}

export interface RuntimeConfig {
  apiBase: string;
  token: string;
  version?: string;
  dev: boolean;
}

export interface WindowControls {
  minimize?: () => void;
  maximize?: () => void;
  toggleMaximize?: () => void;
  close?: () => void;
  isMaximized?: () => Promise<boolean> | boolean;
}

export interface SecretGatorBridge {
  /** Resolves to null while the Electron shell is still booting the engine. */
  getRuntime: () => RuntimeInfo | null | Promise<RuntimeInfo | null>;
  window?: WindowControls;
}

declare global {
  interface Window {
    secretgator?: SecretGatorBridge;
  }
}

/** §4 status light: connecting (yellow) / ready (green) / error (red). */
export type BackendStatus = 'connecting' | 'ready' | 'error';

export type AnalyzeStatus = 'idle' | 'streaming' | 'done' | 'error' | 'stopped';

export interface AnalyzeUsage {
  prompt_tokens?: number;
  completion_tokens?: number;
}

/** The 4 event shapes of the §2.3 SSE stream. */
export type AnalyzeEvent =
  | { type: 'start'; model?: string }
  | { type: 'delta'; text: string }
  | { type: 'done'; finish_reason?: string; usage?: AnalyzeUsage }
  | { type: 'error'; code?: string; message: string };

export type DockTab = 'mapping' | 'analyze';


/** POST /api/ocr 的返回：本地 OCR 的初稿（可编辑，需人工核对）。 */
export interface OcrResult {
  text: string;
  raw_text: string;
  lines: string[];
  lang: string;
  engine: string;
  elapsed_ms: number;
}


/** POST /api/extract 的返回：从 PDF / Word / TXT / Markdown 提取的文字。 */
export interface ExtractResult {
  text: string;
  filename: string;
  format: string;
  pages: number;
  chars: number;
  ocr_pages: number;
  warning: string;
  elapsed_ms: number;
}
