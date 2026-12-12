import { useCallback, useEffect, useRef, useState } from 'react';
import { redactText } from './api';
import type { RedactResponse } from './types';
import { getErrorMessage } from './utils';

export interface UseRedactResult {
  data: RedactResponse | null;
  /** True once the original text changed after a successful redaction. */
  isStale: boolean;
  isLoading: boolean;
  error: string | null;
  redact: (text: string, enableNer: boolean) => Promise<RedactResponse | null>;
  reset: () => void;
}

export function useRedact(sourceText: string): UseRedactResult {
  const [data, setData] = useState<RedactResponse | null>(null);
  const [dataSource, setDataSource] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestIdRef = useRef(0);
  const controllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    return () => {
      controllerRef.current?.abort();
    };
  }, []);

  const redact = useCallback(async (text: string, enableNer: boolean): Promise<RedactResponse | null> => {
    const requestId = requestIdRef.current + 1;
    requestIdRef.current = requestId;
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;

    setIsLoading(true);
    setError(null);

    try {
      const response = await redactText(text, enableNer, controller.signal);
      if (requestId !== requestIdRef.current) return null;
      setData(response);
      setDataSource(text);
      return response;
    } catch (cause) {
      if (requestId !== requestIdRef.current) return null;
      if (controller.signal.aborted) return null;
      setError(getErrorMessage(cause, '脱敏失败，请稍后重试。'));
      return null;
    } finally {
      if (requestId === requestIdRef.current) {
        controllerRef.current = null;
        setIsLoading(false);
      }
    }
  }, []);

  const reset = useCallback(() => {
    requestIdRef.current += 1;
    controllerRef.current?.abort();
    controllerRef.current = null;
    setData(null);
    setDataSource('');
    setError(null);
    setIsLoading(false);
  }, []);

  return {
    data,
    isStale: data !== null && dataSource !== sourceText,
    isLoading,
    error,
    redact,
    reset,
  };
}
