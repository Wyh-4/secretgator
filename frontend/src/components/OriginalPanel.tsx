import {
  ClipboardPaste,
  Eraser,
  FileText,
  Loader2,
  RefreshCw,
  ShieldCheck,
  WifiOff,
} from 'lucide-react';
import type { BackendStatus } from '../lib/types';
import { cn, formatNumber } from '../lib/utils';
import { Button } from './ui/button';
import { Skeleton } from './ui/skeleton';
import { Switch } from './ui/switch';

interface OriginalPanelProps {
  value: string;
  maxLength: number;
  onChange: (value: string) => void;
  onClear: () => void;
  onSample: () => void;
  onRedact: () => void;
  onRetry: () => void;
  redacting: boolean;
  enableNer: boolean;
  onEnableNerChange: (value: boolean) => void;
  backendStatus: BackendStatus;
  backendError: string | null;
}

export function OriginalPanel({
  value,
  maxLength,
  onChange,
  onClear,
  onSample,
  onRedact,
  onRetry,
  redacting,
  enableNer,
  onEnableNerChange,
  backendStatus,
  backendError,
}: OriginalPanelProps) {
  const ready = backendStatus === 'ready';
  const nearLimit = value.length > maxLength * 0.9;
  const canRedact = ready && !redacting && value.trim().length > 0;

  return (
    <section className="dr-panel-left flex min-h-0 min-w-0 flex-col bg-panel/30">
      <header className="flex shrink-0 items-center gap-2 border-b border-line px-3.5 py-2">
        <FileText className="h-3.5 w-3.5 text-accent" />
        <h2 className="text-[12.5px] font-semibold text-ink">原始文本</h2>
        <span className="hidden text-[10.5px] text-muted/70 sm:inline">全程本机处理，不上传</span>
        <div
          className="ml-auto flex items-center gap-1 font-mono text-[10.5px] tabular-nums text-muted/80"
          title="字符数 / 后端上限"
        >
          <span className={cn(nearLimit && 'text-warn')}>{formatNumber(value.length)}</span>
          <span className="text-muted/35">/</span>
          <span>{formatNumber(maxLength)}</span>
          <span className="ml-0.5 hidden sm:inline">字符</span>
        </div>
      </header>

      <div className="relative min-h-0 flex-1 overflow-hidden focus-within:shadow-[inset_0_0_0_1px_rgba(34,211,238,0.22),inset_0_0_28px_-14px_rgba(34,211,238,0.5)]">
        <textarea
          value={value}
          onChange={(event) => onChange(event.target.value)}
          disabled={!ready}
          maxLength={maxLength}
          spellCheck={false}
          autoComplete="off"
          aria-label="原始文本输入"
          placeholder={'粘贴日志、报错堆栈或含密钥的代码片段…\n\n脱敏全程离线；只有你主动点击「AI 智能分析」时，脱敏后的安全文本才会发送给你配置的模型。'}
          onKeyDown={(event) => {
            if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
              event.preventDefault();
              if (canRedact) onRedact();
            }
          }}
          className="dr-textarea h-full w-full resize-none bg-transparent px-3.5 py-3 font-mono text-[12.5px] leading-[1.8] text-ink caret-accent outline-none placeholder:text-muted/40 disabled:opacity-30"
        />

        {!ready ? (
          <BackendGate
            status={backendStatus}
            error={backendError}
            onRetry={onRetry}
          />
        ) : null}
      </div>

      <footer className="flex shrink-0 flex-wrap items-center gap-1.5 border-t border-line px-2.5 py-2">
        <Button variant="ghost" size="sm" onClick={onClear} disabled={!value}>
          <Eraser className="h-3 w-3" />
          清空
        </Button>
        <Button variant="ghost" size="sm" onClick={onSample} disabled={!ready}>
          <ClipboardPaste className="h-3 w-3" />
          粘贴示例
        </Button>

        <span className="mx-0.5 h-4 w-px bg-line" aria-hidden="true" />

        <div
          className="flex items-center gap-1.5 rounded-md border border-line/70 bg-canvas/40 px-2 py-1"
          title="开启软隐私层可识别人名 / 机构 / 地址；关闭后只跑正则层（快速模式）"
        >
          <span className="text-[10.5px] text-muted">软隐私</span>
          <Switch
            checked={enableNer}
            onCheckedChange={onEnableNerChange}
            disabled={!ready}
            label="软隐私检测（人名 / 机构 / 地址）"
          />
        </div>

        <div className="ml-auto flex items-center gap-2">
          <kbd className="hidden items-center gap-1 font-mono text-[9.5px] text-muted/50 md:flex">
            Ctrl
            <span className="text-muted/30">+</span>
            Enter
          </kbd>
          <Button
            variant="primary"
            size="md"
            onClick={onRedact}
            disabled={!canRedact}
            title={ready ? '在本机执行脱敏（Ctrl + Enter）' : '等待本地引擎就绪'}
          >
            {redacting ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <ShieldCheck className="h-3.5 w-3.5" />
            )}
            {redacting ? '脱敏中…' : '脱敏'}
          </Button>
        </div>
      </footer>
    </section>
  );
}

function BackendGate({
  status,
  error,
  onRetry,
}: {
  status: BackendStatus;
  error: string | null;
  onRetry: () => void;
}) {
  const failed = status === 'error';

  return (
    <div className="absolute inset-0 z-10 flex flex-col gap-4 bg-panel/90 p-4 backdrop-blur-[2px]">
      <div
        className={cn(
          'flex items-center gap-2 text-[11.5px]',
          failed ? 'text-danger' : 'text-warn',
        )}
      >
        {failed ? (
          <WifiOff className="h-3.5 w-3.5" />
        ) : (
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
        )}
        <span>{failed ? '本地引擎连接失败' : '本地引擎启动中…'}</span>
      </div>

      <div className="space-y-2.5" aria-hidden="true">
        <Skeleton className="h-3 w-3/4" />
        <Skeleton className="h-3 w-full" />
        <Skeleton className="h-3 w-5/6" />
        <Skeleton className="h-3 w-2/3" />
        <Skeleton className="h-3 w-11/12" />
        <Skeleton className="h-3 w-1/2" />
        <Skeleton className="h-3 w-4/5" />
      </div>

      {failed ? (
        <div className="mt-auto space-y-2 rounded-lg border border-danger/25 bg-danger/[0.07] p-3">
          <p className="break-words text-[11px] leading-relaxed text-muted">
            {error ?? '健康检查未通过，请确认本地引擎已启动。'}
          </p>
          <Button size="sm" variant="danger" onClick={onRetry}>
            <RefreshCw className="h-3 w-3" />
            重试连接
          </Button>
        </div>
      ) : (
        <p className="mt-auto text-[10.5px] leading-relaxed text-muted/60">
          正在等待本地 127.0.0.1 端口握手，通常只需要一两秒。
        </p>
      )}
    </div>
  );
}
