import { useLocale } from '../i18n';
import { Minus, Settings, Square, X } from 'lucide-react';
import { APP_NAME, APP_TAGLINE } from '../lib/constants';
import type { BackendStatus } from '../lib/types';
import { cn } from '../lib/utils';
import { Button } from './ui/button';

interface TitleBarProps {
  status: BackendStatus;
  version?: string | null;
  onOpenSettings: () => void;
  onRetry: () => void;
}

const STATUS_META: Record<BackendStatus, { text: string; color: string }> = {
  connecting: { text: '本地引擎启动中…', color: '#fbbf24' },
  ready: { text: '本地引擎就绪 · 离线可用', color: '#34d399' },
  error: { text: '本地引擎连接失败', color: '#f87171' },
};

export function TitleBar({ status, version, onOpenSettings, onRetry }: TitleBarProps) {
  const { t } = useLocale();
  const meta = STATUS_META[status];
  const controls = typeof window !== 'undefined' ? window.secretgator?.window : undefined;
  const hasBridge = typeof window !== 'undefined' && Boolean(window.secretgator);

  return (
    <header className="drag-region relative z-30 flex h-11 shrink-0 select-none items-center gap-2 border-b border-line bg-panel/85 px-3 backdrop-blur">
      <div className="flex min-w-0 items-center gap-2.5">
        <span className="logo-orb" aria-hidden="true" />
        <span className="truncate text-[13px] font-semibold tracking-tight text-ink">{APP_NAME}</span>
        <span className="hidden items-center rounded border border-line bg-canvas/60 px-1.5 py-[3px] font-mono text-[9px] tracking-[0.18em] text-muted sm:inline-flex">
          {APP_TAGLINE}
        </span>
      </div>

      <div className="flex min-w-0 flex-1 items-center justify-center px-2">
        <div
          className="flex max-w-full items-center gap-2 rounded-full border border-line/70 bg-canvas/50 px-2.5 py-1"
          aria-live="polite"
        >
          <span
            className={cn('status-dot', status === 'connecting' && 'animate-pulse')}
            style={{ color: meta.color }}
            aria-hidden="true"
          />
          <span className="truncate text-[11px] tracking-wide" style={{ color: meta.color }}>
            {t(meta.text)}
          </span>
          {status === 'ready' && version ? (
            <span className="hidden font-mono text-[9.5px] text-muted/60 sm:inline">v{version}</span>
          ) : null}
          {status === 'error' ? (
            <button
              type="button"
              onClick={onRetry}
              className="no-drag rounded px-1 font-mono text-[10px] text-danger/90 underline decoration-danger/40 underline-offset-2 transition-colors hover:bg-danger/10 hover:text-danger"
            >
              {t("重试")}
            </button>
          ) : null}
        </div>
      </div>

      <div className="flex items-center gap-1">
        <Button
          variant="ghost"
          size="icon-sm"
          className="no-drag"
          onClick={onOpenSettings}
          aria-label={t("打开设置")}
          title={t("设置 · 模型与密钥（仅存本机）")}
        >
          <Settings className="h-[15px] w-[15px]" />
        </Button>

        {hasBridge ? (
          <>
            <span className="mx-1 h-4 w-px bg-line" aria-hidden="true" />
            <button
              type="button"
              aria-label={t("最小化")}
              title={t("最小化")}
              onClick={() => controls?.minimize?.()}
              className="no-drag flex h-8 w-8 items-center justify-center rounded-md text-muted transition-colors hover:bg-white/[0.06] hover:text-ink"
            >
              <Minus className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              aria-label={t("最大化")}
              title={t("最大化")}
              onClick={() => {
                if (controls?.toggleMaximize) controls.toggleMaximize();
                else controls?.maximize?.();
              }}
              className="no-drag flex h-8 w-8 items-center justify-center rounded-md text-muted transition-colors hover:bg-white/[0.06] hover:text-ink"
            >
              <Square className="h-3 w-3" />
            </button>
            <button
              type="button"
              aria-label={t("关闭")}
              title={t("关闭")}
              onClick={() => controls?.close?.()}
              className="no-drag flex h-8 w-8 items-center justify-center rounded-md text-muted transition-colors hover:bg-danger/15 hover:text-danger"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </>
        ) : null}
      </div>
    </header>
  );
}
