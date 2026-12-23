import { useLocale } from '../i18n';
import { useId, useRef } from 'react';
import type { KeyboardEvent, ReactNode, Ref } from 'react';
import { ChevronDown, Sparkles, Table2 } from 'lucide-react';
import type { AnalyzeStatus, DockTab } from '../lib/types';
import { cn } from '../lib/utils';

interface InsightDockProps {
  open: boolean;
  tab: DockTab;
  mappingCount: number;
  analyzeStatus: AnalyzeStatus;
  onTabChange: (tab: DockTab) => void;
  onClose: () => void;
  children: ReactNode;
}

const STATUS_DOT: Record<AnalyzeStatus, string> = {
  idle: 'bg-muted/50',
  streaming: 'bg-accent animate-pulse',
  done: 'bg-success',
  error: 'bg-danger',
  stopped: 'bg-warn',
};

export function InsightDock({
  open,
  tab,
  mappingCount,
  analyzeStatus,
  onTabChange,
  onClose,
  children,
}: InsightDockProps) {
  const { t } = useLocale();
  const id = useId();
  const mappingTab = useRef<HTMLButtonElement>(null);
  const analyzeTab = useRef<HTMLButtonElement>(null);
  if (!open) return null;

  const handleTabKeyDown = (event: KeyboardEvent<HTMLDivElement>): void => {
    let next: DockTab;
    switch (event.key) {
      case 'ArrowLeft':
      case 'ArrowRight':
        next = tab === 'mapping' ? 'analyze' : 'mapping';
        break;
      case 'Home':
        next = 'mapping';
        break;
      case 'End':
        next = 'analyze';
        break;
      default:
        return;
    }
    event.preventDefault();
    onTabChange(next);
    (next === 'mapping' ? mappingTab : analyzeTab).current?.focus();
  };

  return (
    <section className="relative z-20 flex shrink-0 flex-col border-t border-line bg-panel/95">
      <div className="flex h-9 shrink-0 items-center gap-1 px-2">
        <div role="tablist" aria-label={t("底部面板")} onKeyDown={handleTabKeyDown} className="flex items-center gap-1">
          <DockTabButton
            buttonRef={mappingTab}
            id={`${id}-mapping`}
            panelId={`${id}-panel`}
            active={tab === 'mapping'}
            onClick={() => onTabChange('mapping')}
            icon={<Table2 className="h-3 w-3" />}
            label={t("映射表")}
            badge={mappingCount > 0 ? mappingCount : null}
          />
          <DockTabButton
            buttonRef={analyzeTab}
            id={`${id}-analyze`}
            panelId={`${id}-panel`}
            active={tab === 'analyze'}
            onClick={() => onTabChange('analyze')}
            icon={<Sparkles className="h-3 w-3" />}
            label={t("AI 分析")}
            dot={STATUS_DOT[analyzeStatus]}
          />
        </div>

        <span className="ml-auto hidden font-mono text-[9px] tracking-wide text-muted/40 sm:inline">
          {tab === 'mapping' ? 'PLACEHOLDER MAP · LOCAL ONLY' : 'SSE STREAM · VIA YOUR MODEL'}
        </span>

        <button
          type="button"
          onClick={onClose}
          aria-label={t("收起底部面板")}
          title={t("收起底部面板")}
          className="ml-1 flex h-6 w-6 items-center justify-center rounded-md text-muted/70 transition-colors hover:bg-white/[0.06] hover:text-ink"
        >
          <ChevronDown className="h-3.5 w-3.5" />
        </button>
      </div>

      <div
        id={`${id}-panel`}
        role="tabpanel"
        aria-labelledby={`${id}-${tab}`}
        tabIndex={0}
        className="h-[clamp(196px,30vh,320px)] min-h-0 overflow-hidden border-t border-line/60 bg-panel focus-visible:outline focus-visible:outline-1 focus-visible:outline-accent"
      >
        {children}
      </div>
    </section>
  );
}

function DockTabButton({
  buttonRef,
  id,
  panelId,
  active,
  onClick,
  icon,
  label,
  badge,
  dot,
}: {
  buttonRef: Ref<HTMLButtonElement>;
  id: string;
  panelId: string;
  active: boolean;
  onClick: () => void;
  icon: ReactNode;
  label: string;
  badge?: number | null;
  dot?: string;
}) {
  return (
    <button
      ref={buttonRef}
      id={id}
      type="button"
      role="tab"
      aria-selected={active}
      aria-controls={panelId}
      tabIndex={active ? 0 : -1}
      onClick={onClick}
      className={cn(
        'flex h-7 items-center gap-1.5 rounded-md px-2 text-[10.5px] transition-colors focus-visible:outline focus-visible:outline-1 focus-visible:outline-accent',
        active
          ? 'bg-white/[0.06] text-ink shadow-[inset_0_-1px_0_0_#22d3ee]'
          : 'text-muted/70 hover:bg-white/[0.03] hover:text-ink',
      )}
    >
      <span className={cn(active && 'text-accent')}>{icon}</span>
      {label}
      {dot ? <span className={cn('h-1.5 w-1.5 rounded-full', dot)} /> : null}
      {badge ? (
        <span className="rounded border border-accent/25 bg-accent/10 px-1 font-mono text-[9px] leading-[14px] text-accent">
          {badge}
        </span>
      ) : null}
    </button>
  );
}
