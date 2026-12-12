import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, streamAnalyze } from './api';
import type { AnalyzeStatus, AnalyzeUsage } from './types';
import { getErrorMessage } from './utils';

export interface AnalyzeError {
  code?: string;
  message: string;
}

export interface AnalyzeState {
  status: AnalyzeStatus;
  text: string;
  model: string | null;
  finishReason: string | null;
  usage: AnalyzeUsage | null;
  error: AnalyzeError | null;
  /** Redacted text this run was started with — prevents cross-run mixing. */
  snapshot: string | null;
  startedAt: number | null;
  endedAt: number | null;
}

const INITIAL_STATE: AnalyzeState = {
  status: 'idle',
  text: '',
  model: null,
  finishReason: null,
  usage: null,
  error: null,
  snapshot: null,
  startedAt: null,
  endedAt: null,
};

export interface UseAnalyzeResult {
  state: AnalyzeState;
  start: (redactedText: string, instruction?: string) => Promise<void>;
  stop: () => void;
  clear: () => void;
}

/**
 * Owns one SSE analysis run. The AbortController backs the "停止" button and
 * guarantees late deltas from an abandoned run are dropped.
 */
export function useAnalyze(): UseAnalyzeResult {
  const [state, setState] = useState<AnalyzeState>(INITIAL_STATE);
  const controllerRef = useRef<AbortController | null>(null);
  const runIdRef = useRef(0);
  const activeRef = useRef(false);

  useEffect(() => {
    return () => {
      activeRef.current = false;
      controllerRef.current?.abort();
    };
  }, []);

  const stop = useCallback(() => {
    activeRef.current = false;
    runIdRef.current += 1;
    controllerRef.current?.abort();
    controllerRef.current = null;
    setState((previous) =>
      previous.status === 'streaming'
        ? { ...previous, status: 'stopped', endedAt: Date.now() }
        : previous,
    );
  }, []);

  const clear = useCallback(() => {
    activeRef.current = false;
    runIdRef.current += 1;
    controllerRef.current?.abort();
    controllerRef.current = null;
    setState(INITIAL_STATE);
  }, []);

  const start = useCallback(async (redactedText: string, instruction?: string): Promise<void> => {
    activeRef.current = false;
    runIdRef.current += 1;
    controllerRef.current?.abort();

    const runId = runIdRef.current;
    const controller = new AbortController();
    controllerRef.current = controller;
    activeRef.current = true;

    setState({
      status: 'streaming',
      text: '',
      model: null,
      finishReason: null,
      usage: null,
      error: null,
      snapshot: redactedText,
      startedAt: Date.now(),
      endedAt: null,
    });

    try {
      await streamAnalyze({
        redactedText,
        instruction,
        signal: controller.signal,
        onEvent: (event) => {
          if (runId !== runIdRef.current || !activeRef.current) return;
          switch (event.type) {
            case 'start':
              setState((previous) => ({ ...previous, model: event.model ?? null }));
              break;
            case 'delta':
              setState((previous) => ({ ...previous, text: previous.text + event.text }));
              break;
            case 'done':
              activeRef.current = false;
              setState((previous) => ({
                ...previous,
                status: 'done',
                finishReason: event.finish_reason ?? null,
                usage: event.usage ?? null,
                endedAt: Date.now(),
              }));
              break;
            case 'error':
              activeRef.current = false;
              setState((previous) => ({
                ...previous,
                status: 'error',
                error: { code: event.code, message: event.message || '分析失败，请稍后重试。' },
                endedAt: Date.now(),
              }));
              break;
          }
        },
      });
    } catch (cause) {
      if (runId !== runIdRef.current) return;
      if (controller.signal.aborted) {
        setState((previous) =>
          previous.status === 'streaming'
            ? { ...previous, status: 'stopped', endedAt: Date.now() }
            : previous,
        );
        return;
      }
      const message = getErrorMessage(cause, '分析失败，请稍后重试。');
      setState((previous) => ({
        ...previous,
        status: 'error',
        error: { code: cause instanceof ApiError ? cause.code : undefined, message },
        endedAt: Date.now(),
      }));
    } finally {
      if (runId === runIdRef.current) {
        controllerRef.current = null;
        activeRef.current = false;
      }
    }
  }, []);

  return { state, start, stop, clear };
}
