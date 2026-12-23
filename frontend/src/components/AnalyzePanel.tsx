import { useLocale } from '../i18n';
import { useEffect, useRef } from 'react';
import {
  Loader2,
  Play,
  RotateCcw,
  Sparkles,
  Square,
  Trash2,
  TriangleAlert,
  XCircle,
} from 'lucide-react';
import type { AnalyzeState } from '../lib/useAnalyze';
import type { AnalyzeStatus } from '../lib/types';
import { cn, formatDuration, formatNumber } from '../lib/utils';
import { Badge } from './ui/badge';
import { Button } from './ui/button';
import { Input } from './ui/input';

interface AnalyzePanelProps {
  state: AnalyzeState;
  snapshotStale: boolean;
  disabled: boolean;
  instruction: string;
  onInstructionChange: (value: string) => void;
  onStart: () => void;
  onStop: () => void;
  onClear: () => void;
}

export function AnalyzePanel({
  state,
  snapshotStale,
  disabled,
  instruction,
  onInstructionChange,
  onStart,
  onStop,
  onClear,
}: AnalyzePanelProps) {
  const { t } = useLocale();
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const followRef = useRef(true);

  useEffect(() => {
    followRef.current = true;
  }, [state.startedAt]);

  useEffect(() => {
    if (!followRef.current) return;
    const node = scrollRef.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [state.text, state.status]);

  const streaming = state.status === 'streaming';
  const duration =
    state.startedAt !== null && state.endedAt !== null ? state.endedAt - state.startedAt : null;

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex shrink-0 flex-wrap items-center gap-2 border-b border-line/60 px-3 py-1.5">
        <Sparkles className="h-3 w-3 text-violet" />
        <span className="text-[11px] font-medium text-ink">{t("AI 智能分析")}</span>
        <StatusBadge status={state.status} />
        {state.model ? (
          <span className="hidden font-mono text-[9.5px] text-muted/60 sm:inline">{state.model}</span>
        ) : null}

        <div className="ml-auto flex items-center gap-1.5">
          <Input
            value={instruction}
            onChange={(event) => onInstructionChange(event.target.value)}
            disabled={streaming}
            placeholder={t("附加分析要求（可选）")}
            aria-label={t("附加分析要求")}
            className="h-7 w-[220px] max-w-[42vw] text-[10.5px]"
          />
          {streaming ? (
            <Button variant="danger" size="sm" onClick={onStop} title={t("中止本次流式分析")}>
              <Square className="h-2.5 w-2.5 fill-current" />
              {t("停止")}
            </Button>
          ) : (
            <Button
              variant="secondary"
              size="sm"
              onClick={onStart}
              disabled={disabled}
              title={disabled ? t("请先完成脱敏，且结果未过期") : t("基于当前脱敏文本发起分析")}
            >
              {state.status === 'idle' ? <Play className="h-3 w-3" /> : <RotateCcw className="h-3 w-3" />}
              {state.status === 'idle' ? t("开始分析") : t("重新分析")}
            </Button>
          )}
          <Button
            variant="ghost"
            size="sm"
            onClick={onClear}
            disabled={streaming || state.status === 'idle'}
            title={t("清空分析结果")}
          >
            <Trash2 className="h-3 w-3" />
          </Button>
        </div>
      </div>

      <div className="flex shrink-0 flex-wrap items-center gap-3 border-b border-line/40 px-3 py-1 font-mono text-[9.5px] tabular-nums text-muted/55">
        <span>{formatNumber(state.text.length)} {t("字")}</span>
        {duration !== null ? <span>{t("用时")} {formatDuration(duration)}</span> : null}
        {state.finishReason ? <span>finish: {state.finishReason}</span> : null}
        {state.usage ? (
          <span>
            tokens {state.usage.prompt_tokens ?? '—'}↑ / {state.usage.completion_tokens ?? '—'}↓
          </span>
        ) : null}
        {snapshotStale ? (
          <span className="ml-auto flex items-center gap-1 text-warn/85">
            <TriangleAlert className="h-2.5 w-2.5" />
            {t("当前脱敏文本已更新，本结果基于旧快照")}
          </span>
        ) : null}
      </div>

      <div
        ref={scrollRef}
        onScroll={() => {
          const node = scrollRef.current;
          if (!node) return;
          const distance = node.scrollHeight - node.scrollTop - node.clientHeight;
          followRef.current = distance < 48;
        }}
        className="min-h-0 flex-1 overflow-auto px-3.5 py-3"
      >
        {state.status === 'idle' ? (
          <IdleIntro disabled={disabled} />
        ) : (
          <div className="space-y-3">
            {snapshotStale ? (
              <div className="flex items-start gap-2 rounded-lg border border-warn/25 bg-warn/[0.06] px-3 py-2 text-[10.5px] leading-relaxed text-warn/90">
                <TriangleAlert className="mt-0.5 h-3 w-3 shrink-0" />
                {t("为避免串台，此面板保留的是旧文本快照的分析结果。请基于最新的脱敏结果重新分析。")}
              </div>
            ) : null}

            {state.text ? (
              <div className="whitespace-pre-wrap break-words text-[12.5px] leading-[1.9] text-ink/90">
                {state.text}
                {streaming ? <span className="dr-caret" aria-hidden="true" /> : null}
              </div>
            ) : streaming ? (
              <div className="flex items-center gap-2 py-2 text-[11.5px] text-muted">
                <Loader2 className="h-3.5 w-3.5 animate-spin text-accent" />
                {t("正在等待模型响应…")}
              </div>
            ) : state.status === 'done' ? (
              <p className="py-2 text-[11.5px] text-muted/60">{t("模型没有返回任何内容。")}</p>
            ) : null}

            {state.error ? (
              <div className="rounded-lg border border-danger/30 bg-danger/[0.08] p-2.5">
                <div className="flex items-center gap-1.5 text-[11px] font-medium text-danger">
                  <XCircle className="h-3.5 w-3.5" />
                  {t("分析失败")}
                  {state.error.code ? (
                    <span className="font-mono text-[9.5px] font-normal opacity-70">
                      {state.error.code}
                    </span>
                  ) : null}
                </div>
                <p className="mt-1 break-words text-[11px] leading-relaxed text-danger/90">
                  {t(state.error.message)}
                </p>
                <p className="mt-1 text-[10px] leading-relaxed text-muted/55">
                  {t("请检查设置中的 Base URL、Model 与 API Key。脱敏功能不依赖网络，始终可用。")}
                </p>
              </div>
            ) : null}

            {state.status === 'stopped' ? (
              <p className="text-[10.5px] text-muted/55">{t("已停止生成，以上为已接收到的内容。")}</p>
            ) : null}
          </div>
        )}
      </div>
    </div>
  );
}

function StatusBadge({ status }: { status: AnalyzeStatus }) {
  const { t } = useLocale();
  switch (status) {
    case 'streaming':
      return (
        <Badge variant="accent">
          <Loader2 className="h-2.5 w-2.5 animate-spin" />
          {t("分析中")}
        </Badge>
      );
    case 'done':
      return <Badge variant="success">{t("已完成")}</Badge>;
    case 'error':
      return <Badge variant="danger">{t("分析失败")}</Badge>;
    case 'stopped':
      return <Badge variant="warn">{t("已停止")}</Badge>;
    default:
      return <Badge>{t("待分析")}</Badge>;
  }
}

function IdleIntro({ disabled }: { disabled: boolean }) {
  const { t } = useLocale();
  return (
    <div className="flex h-full min-h-[150px] flex-col items-center justify-center gap-2.5 px-6 text-center">
      <div
        className={cn(
          'flex h-10 w-10 items-center justify-center rounded-xl border border-violet/25 bg-violet/[0.08]',
          disabled && 'opacity-50',
        )}
      >
        <Sparkles className="h-4 w-4 text-violet" />
      </div>
      <p className="text-[12px] text-ink/70">{t("把脱敏后的安全文本交给你的模型")}</p>
      <p className="max-w-[420px] text-[10.5px] leading-relaxed text-muted/55">
        {t("分析请求只包含右侧的占位符文本，原文与映射表不会离开本机。请先在设置中配置 Base URL、Model 与 API Key。")}
      </p>
      {disabled ? (
        <p className="font-mono text-[9.5px] text-warn/70">{t("请先完成脱敏，且结果未过期")}</p>
      ) : null}
    </div>
  );
}
