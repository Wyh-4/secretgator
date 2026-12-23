import { useLocale } from '../../i18n';
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import { Info, TriangleAlert, X, XCircle, CheckCircle2 } from 'lucide-react';
import { TOAST_DURATION_MS } from '../../lib/constants';
import { cn } from '../../lib/utils';

export type ToastVariant = 'info' | 'success' | 'error' | 'warn';

export interface ToastOptions {
  title: string;
  description?: string;
  variant?: ToastVariant;
  duration?: number;
}

interface ToastItem extends Required<Omit<ToastOptions, 'duration'>> {
  id: number;
}

interface ToastApi {
  toast: (options: ToastOptions) => void;
}

const ToastContext = createContext<ToastApi | null>(null);

const ICONS = {
  info: Info,
  success: CheckCircle2,
  error: XCircle,
  warn: TriangleAlert,
} as const;

const ACCENTS: Record<ToastVariant, string> = {
  info: 'border-accent/35 text-accent',
  success: 'border-success/35 text-success',
  error: 'border-danger/40 text-danger',
  warn: 'border-warn/35 text-warn',
};

export function ToastProvider({ children }: { children: ReactNode }) {
  const { t } = useLocale();
  const [items, setItems] = useState<ToastItem[]>([]);
  const counterRef = useRef(0);
  const timersRef = useRef<Set<number>>(new Set());

  useEffect(() => {
    const timers = timersRef.current;
    return () => {
      timers.forEach((timer) => window.clearTimeout(timer));
      timers.clear();
    };
  }, []);

  const dismiss = useCallback((id: number) => {
    setItems((previous) => previous.filter((item) => item.id !== id));
  }, []);

  const toast = useCallback(
    (options: ToastOptions) => {
      const id = counterRef.current + 1;
      counterRef.current = id;
      const item: ToastItem = {
        id,
        title: options.title,
        description: options.description ?? '',
        variant: options.variant ?? 'info',
      };
      setItems((previous) => [...previous.slice(-3), item]);
      const timer = window.setTimeout(() => {
        timersRef.current.delete(timer);
        dismiss(id);
      }, options.duration ?? TOAST_DURATION_MS);
      timersRef.current.add(timer);
    },
    [dismiss],
  );

  return (
    <ToastContext.Provider value={{ toast }}>
      {children}
      <div className="pointer-events-none fixed bottom-4 right-4 z-[80] flex w-[340px] max-w-[calc(100vw-2rem)] flex-col gap-2">
        {items.map((item) => {
          const Icon = ICONS[item.variant];
          return (
            <div
              key={item.id}
              role="status"
              className={cn(
                'dr-toast pointer-events-auto flex items-start gap-2.5 rounded-lg border bg-panel/95 p-3 shadow-[0_18px_40px_-18px_rgba(0,0,0,0.9)] backdrop-blur',
                ACCENTS[item.variant],
              )}
            >
              <Icon className="mt-0.5 h-4 w-4 shrink-0" />
              <div className="min-w-0 flex-1">
                <p className="text-[12.5px] font-medium leading-snug text-ink">{t(item.title)}</p>
                {item.description ? (
                  <p className="mt-0.5 break-words text-[11px] leading-relaxed text-muted">
                    {t(item.description)}
                  </p>
                ) : null}
              </div>
              <button
                type="button"
                aria-label={t("关闭提示")}
                onClick={() => dismiss(item.id)}
                className="mt-0.5 rounded p-0.5 text-muted/70 transition-colors hover:bg-white/10 hover:text-ink"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastApi {
  const context = useContext(ToastContext);
  if (!context) throw new Error('useToast must be used inside <ToastProvider>');
  return context;
}
