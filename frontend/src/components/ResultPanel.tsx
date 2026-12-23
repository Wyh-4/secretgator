import { useLocale } from '../i18n';
import { useEffect, useRef, useState } from 'react';
import {
  Check,
  Copy,
  Loader2,
  ShieldCheck,
  Sparkles,
  Table2,
  TriangleAlert,
} from 'lucide-react';
import type { BackendStatus, RedactResponse, RedactSpan } from '../lib/types';
import { cn, copyText, formatDuration } from '../lib/utils';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { HighlightedText } from './HighlightedText';
import { useToast } from './ui/toast';

interface ResultPanelProps {
  data: RedactResponse | null;
  stale: boolean;
  error: string | null;
  backendStatus: BackendStatus;
  analyzing: boolean;
  mappingOpen: boolean;
  onAnalyze: () => void;
  onToggleMapping: () => void;
  onLocateSpan: (span: RedactSpan) => void;
}

export function ResultPanel({
  data,
  stale,
  error,
  backendStatus,
  analyzing,
  mappingOpen,
  onAnalyze,
  onToggleMapping,
  onLocateSpan,
}: ResultPanelProps) {
  const { t } = useLocale();
  const { toast } = useToast();
  const [copied, setCopied] = useState(false);
  const copiedTimer = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (copiedTimer.current !== null) window.clearTimeout(copiedTimer.current);
    };
  }, []);

  useEffect(() => {
    setCopied(false);
  }, [data?.redacted_text]);

  const handleCopy = async (): Promise<void> => {
    if (!data) return;
    const ok = await copyText(data.redacted_text);
    if (!ok) {
      toast({
        variant: 'error',
        title: t("复制失败"),
        description: t("剪贴板不可用，请手动选择文本复制。"),
      });
      return;
    }
    setCopied(true);
    if (copiedTimer.current !== null) window.clearTimeout(copiedTimer.current);
    copiedTimer.current = window.setTimeout(() => setCopied(false), 1800);
    toast({
      variant: 'success',
      title: t("已复制脱敏结果"),
      description: t("安全文本已写入剪贴板，可直接粘贴给大模型。"),
    });
  };

  const ready = backendStatus === 'ready';
  const aiDisabled = !data || stale || !ready;
  const aiTitle = !data
    ? t("请先完成脱敏")
    : stale
      ? t("内容已变更，请先重新脱敏")
      : !ready
        ? t("等待本地引擎就绪")
        : t("只发送脱敏后的文本给设置中的模型");

  return (
    <section className="flex min-h-0 min-w-0 flex-col bg-panel/30">
      <header className="flex shrink-0 items-center gap-2 border-b border-line px-3.5 py-2">
        <ShieldCheck className="h-3.5 w-3.5 text-success" />
        <h2 className="text-[12.5px] font-semibold text-ink">{t("脱敏结果")}</h2>
        {data ? (
          <span className="hidden items-center gap-1 font-mono text-[10px] tabular-nums text-muted/80 sm:flex">
            {data.stats.total} {t("处")}
            <span className="text-muted/30">·</span>
            {formatDuration(data.stats.elapsed_ms)}
          </span>
        ) : null}
        <div className="ml-auto">
          {stale ? (
            <Badge variant="warn">{t("已过期")}</Badge>
          ) : data ? (
            <Badge variant="success">{t("已脱敏")}</Badge>
          ) : (
            <Badge>{t("待脱敏")}</Badge>
          )}
        </div>
      </header>

      <div className="relative min-h-0 flex-1 overflow-auto">
        {stale ? (
          <div className="sticky top-0 z-10 flex items-center gap-2 border-b border-warn/25 bg-[#221c0e]/95 px-3.5 py-2 text-[11px] text-warn backdrop-blur">
            <TriangleAlert className="h-3.5 w-3.5 shrink-0" />
            {t("内容已变更，请重新脱敏")}
          </div>
        ) : null}

        {error ? (
          <div className="m-3 flex items-start gap-2 rounded-lg border border-danger/30 bg-danger/[0.08] px-3 py-2 text-[11px] leading-relaxed text-danger">
            <TriangleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <span className="break-words">{t("脱敏失败 ·")} {t(error)}</span>
          </div>
        ) : null}

        {data ? (
          <div className={cn('px-3.5 py-3 transition-opacity duration-200', stale && 'opacity-45')}>
            <HighlightedText
              text={data.redacted_text}
              spans={data.spans}
              onSpanClick={stale ? undefined : onLocateSpan}
            />
          </div>
        ) : (
          <EmptyResult />
        )}
      </div>

      <footer className="flex shrink-0 flex-wrap items-center gap-1.5 border-t border-line px-2.5 py-2">
        <Button
          variant="secondary"
          size="sm"
          onClick={() => void handleCopy()}
          disabled={!data}
          title={t("复制脱敏后的安全文本")}
        >
          {copied ? <Check className="h-3 w-3 text-success" /> : <Copy className="h-3 w-3" />}
          {copied ? t("已复制") : t("复制结果")}
        </Button>

        <Button
          variant={mappingOpen ? 'secondary' : 'ghost'}
          size="sm"
          onClick={onToggleMapping}
          disabled={!data}
          title={t("展开占位符映射表")}
        >
          <Table2 className="h-3 w-3" />
          {t("映射表")}
          {data && data.entities.length > 0 ? (
            <Badge variant="accent" className="ml-0.5">
              {data.entities.length}
            </Badge>
          ) : null}
        </Button>

        <div className="ml-auto flex items-center gap-2">
          <span className="hidden text-[9.5px] text-muted/50 lg:inline">{t("点击高亮可在映射表定位")}</span>
          {analyzing ? (
            <span className="flex items-center gap-1 font-mono text-[10px] text-accent">
              <Loader2 className="h-3 w-3 animate-spin" />
              {t("分析中")}
            </span>
          ) : null}
          <Button
            variant="violet"
            size="md"
            onClick={onAnalyze}
            disabled={aiDisabled}
            title={aiTitle}
          >
            <Sparkles className="h-3.5 w-3.5" />
            {analyzing ? t("查看分析") : t("AI 智能分析")}
          </Button>
        </div>
      </footer>
    </section>
  );
}

function EmptyResult() {
  const { t } = useLocale();
  return (
    <div className="flex h-full flex-col items-center justify-center gap-3 px-8 text-center">
      <div className="relative flex h-12 w-12 items-center justify-center rounded-xl border border-line bg-panel/70">
        <ShieldCheck className="h-5 w-5 text-muted/50" />
        <span className="absolute -right-1 -top-1 h-2 w-2 rounded-full bg-accent/60" />
      </div>
      <div>
        <p className="text-[12.5px] text-ink/70">{t("脱敏结果将在此显示")}</p>
        <p className="mx-auto mt-1 max-w-[290px] text-[11px] leading-relaxed text-muted/60">
          {t("在左侧粘贴文本后点击「脱敏」，敏感信息会在本机被替换为类型占位符。")}
        </p>
      </div>
    </div>
  );
}
