import { useCallback, useEffect, useState } from 'react';
import { ApiError, fetchHealth } from './api';
import { HEALTH_MAX_BACKOFF_MS, HEALTH_POLL_INTERVAL_MS, HEALTH_REQUEST_TIMEOUT_MS } from './constants';
import type { BackendStatus, HealthResponse } from './types';
import { getErrorMessage } from './utils';

export interface BackendHealthState {
  status: BackendStatus;
  health: HealthResponse | null;
  error: string | null;
  lastCheckedAt: number | null;
  retry: () => void;
}

/**
 * §4: `/api/health` every 5s; failures back off exponentially (5s → 10s →
 * 20s → 30s cap). A manual retry restarts immediately.
 */
export function useBackendHealth(): BackendHealthState {
  const [status, setStatus] = useState<BackendStatus>('connecting');
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lastCheckedAt, setLastCheckedAt] = useState<number | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    let timer: number | undefined;
    let failures = 0;

    const schedule = (delay: number): void => {
      timer = window.setTimeout(() => {
        void tick();
      }, delay);
    };

    const tick = async (): Promise<void> => {
      if (cancelled) return;
      const controller = new AbortController();
      const timeout = window.setTimeout(() => controller.abort(), HEALTH_REQUEST_TIMEOUT_MS);
      try {
        const response = await fetchHealth(controller.signal);
        window.clearTimeout(timeout);
        if (cancelled) return;
        failures = 0;
        setHealth(response);
        setStatus('ready');
        setError(null);
        setLastCheckedAt(Date.now());
        schedule(HEALTH_POLL_INTERVAL_MS);
      } catch (cause) {
        window.clearTimeout(timeout);
        if (cancelled) return;

        // Electron bridge exists but the backend handshake has not landed yet.
        if (cause instanceof ApiError && cause.code === 'RUNTIME_NOT_READY') {
          setStatus('connecting');
          setError(null);
          setLastCheckedAt(Date.now());
          schedule(HEALTH_POLL_INTERVAL_MS);
          return;
        }

        failures += 1;
        setHealth(null);
        setStatus('error');
        setError(
          controller.signal.aborted
            ? '本地引擎响应超时。'
            : getErrorMessage(cause, '本地引擎没有响应。'),
        );
        setLastCheckedAt(Date.now());
        const backoff = Math.min(HEALTH_POLL_INTERVAL_MS * 2 ** (failures - 1), HEALTH_MAX_BACKOFF_MS);
        schedule(backoff);
      }
    };

    setStatus('connecting');
    setError(null);
    void tick();

    return () => {
      cancelled = true;
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [attempt]);

  const retry = useCallback(() => {
    setAttempt((value) => value + 1);
  }, []);

  return { status, health, error, lastCheckedAt, retry };
}
