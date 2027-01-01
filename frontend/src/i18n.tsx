import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';
import { english } from './locales/en';

export type Locale = 'zh-CN' | 'en-US';
type Values = Record<string, string | number>;
export type Translate = (message: string, values?: Values) => string;

const STORAGE_KEY = 'secretgator.locale';

export function translate(locale: Locale, message: string, values: Values = {}): string {
  const template = locale === 'en-US' ? (english[message] ?? message) : message;
  return template.replace(/\{(\w+)\}/g, (match, name: string) =>
    Object.prototype.hasOwnProperty.call(values, name) ? String(values[name]) : match,
  );
}

function readLocale(): Locale {
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (saved === 'zh-CN' || saved === 'en-US') return saved;
  } catch {
    // Storage may be unavailable. Keep following the system language.
  }
  const language = typeof window === 'undefined' ? '' : window.navigator?.language;
  return /^zh(?:[-_]|$)/i.test(language ?? '') ? 'zh-CN' : 'en-US';
}

interface LocaleContextValue {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  t: Translate;
}

const LocaleContext = createContext<LocaleContextValue | null>(null);

export function LocaleProvider({ children }: { children: ReactNode }) {
  const [locale, updateLocale] = useState<Locale>(readLocale);
  const setLocale = useCallback((next: Locale) => {
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // The selection still applies for the current session.
    }
    updateLocale(next);
  }, []);
  useEffect(() => {
    document.documentElement.lang = locale;
    document.title = locale === 'zh-CN' ? 'SecretGator · 本地脱敏' : 'SecretGator · Local redaction';
  }, [locale]);
  const t = useCallback<Translate>((message, values) => translate(locale, message, values), [locale]);
  return <LocaleContext.Provider value={{ locale, setLocale, t }}>{children}</LocaleContext.Provider>;
}

export function useLocale(): LocaleContextValue {
  const context = useContext(LocaleContext);
  if (!context) throw new Error('useLocale must be used inside LocaleProvider');
  return context;
}
