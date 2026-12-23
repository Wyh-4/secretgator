import { useLocale } from '../i18n';
import { useEffect, useMemo, useRef, useState } from 'react';
import { Lock, RotateCcw, Search, Table2 } from 'lucide-react';
import type { Entity } from '../lib/types';
import { cn, copyText, entityKey, getEntityMeta } from '../lib/utils';
import { Button } from './ui/button';
import { Input } from './ui/input';
import { useToast } from './ui/toast';

const ALL_TYPES = 'ALL';

interface MappingPanelProps {
  entities: Entity[];
  stale: boolean;
  selectedKey: string | null;
  onSelectEntity: (entity: Entity) => void;
}

export function MappingPanel({ entities, stale, selectedKey, onSelectEntity }: MappingPanelProps) {
  const { t } = useLocale();
  const { toast } = useToast();
  const [query, setQuery] = useState('');
  const [typeFilter, setTypeFilter] = useState<string>(ALL_TYPES);
  const rowRefs = useRef<Map<string, HTMLTableRowElement>>(new Map());

  const typeCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const entity of entities) {
      counts.set(entity.type, (counts.get(entity.type) ?? 0) + 1);
    }
    return Array.from(counts.entries())
      .map(([type, count]) => ({ type, count }))
      .sort((a, b) => b.count - a.count || a.type.localeCompare(b.type));
  }, [entities]);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return entities.filter((entity) => {
      if (typeFilter !== ALL_TYPES && entity.type !== typeFilter) return false;
      if (!needle) return true;
      const meta = getEntityMeta(entity.type);
      return (
        entity.original.toLowerCase().includes(needle) ||
        entity.placeholder.toLowerCase().includes(needle) ||
        entity.type.toLowerCase().includes(needle) ||
        meta.label.toLowerCase().includes(needle) ||
        t(meta.label).toLowerCase().includes(needle)
      );
    });
  }, [entities, query, typeFilter, t]);

  // Locating a highlight from the result pane resets filters so the row is visible.
  useEffect(() => {
    if (!selectedKey) return;
    if (!entities.some((entity) => entityKey(entity) === selectedKey)) return;
    setQuery('');
    setTypeFilter(ALL_TYPES);
  }, [selectedKey, entities]);

  useEffect(() => {
    if (!selectedKey) return;
    rowRefs.current.get(selectedKey)?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }, [selectedKey, filtered]);

  const handleRestore = async (entity: Entity): Promise<void> => {
    const ok = await copyText(entity.original);
    if (ok) {
      toast({
        variant: 'success',
        title: t("已复制原文到剪贴板"),
        description: t('{placeholder} 对应的原文已还原。', { placeholder: entity.placeholder }),
      });
    } else {
      toast({
        variant: 'error',
        title: t("复制失败"),
        description: t("剪贴板不可用，请手动选择原文复制。"),
      });
    }
  };

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex shrink-0 flex-wrap items-center gap-2 border-b border-line/60 px-3 py-1.5">
        <div className="relative w-[190px] max-w-full">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3 w-3 -translate-y-1/2 text-muted/50" />
          <Input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t("筛选原文 / 占位符 / 类型")}
            aria-label={t("筛选映射表")}
            className="h-7 pl-7 text-[11px]"
          />
        </div>

        <div className="flex min-w-0 flex-1 items-center gap-1 overflow-x-auto pb-0.5">
          <TypeChip
            active={typeFilter === ALL_TYPES}
            label={t("全部")}
            count={entities.length}
            color="#8b98a5"
            onClick={() => setTypeFilter(ALL_TYPES)}
          />
          {typeCounts.map(({ type, count }) => {
            const meta = getEntityMeta(type);
            return (
              <TypeChip
                key={type}
                active={typeFilter === type}
                label={t(meta.label)}
                count={count}
                color={meta.color}
                onClick={() => setTypeFilter(type)}
              />
            );
          })}
        </div>

        <span className="hidden shrink-0 items-center gap-1 text-[9.5px] text-muted/45 xl:flex">
          <Lock className="h-2.5 w-2.5" />
          {t("仅存本机内存")}
        </span>
      </div>

      {stale ? (
        <div className="shrink-0 border-b border-warn/20 bg-warn/[0.06] px-3 py-1 text-[10px] text-warn/90">
          {t("映射表来自上一次脱敏结果，重新脱敏后会更新。")}
        </div>
      ) : null}

      <div className="min-h-0 flex-1 overflow-auto">
        {entities.length === 0 ? (
          <EmptyMapping
            title={t("暂无映射数据")}
            description={t("完成一次脱敏后，这里会列出实体类型、原文、占位符与出现次数。")}
          />
        ) : filtered.length === 0 ? (
          <EmptyMapping title={t("没有匹配的实体")} description={t("换一个关键词，或点击「全部」查看所有类型。")} />
        ) : (
          <table className="w-full min-w-[560px] table-fixed border-collapse text-left">
            <thead className="sticky top-0 z-10 bg-panel/95 backdrop-blur">
              <tr className="border-b border-line text-[9.5px] uppercase tracking-[0.12em] text-muted/70">
                <th scope="col" className="w-[104px] px-3 py-1.5 font-medium">
                  {t("类型")}
                </th>
                <th scope="col" className="px-3 py-1.5 font-medium">
                  {t("原文")}
                </th>
                <th scope="col" className="w-[170px] px-3 py-1.5 font-medium">
                  {t("占位符")}
                </th>
                <th scope="col" className="w-[54px] px-2 py-1.5 text-right font-medium">
                  {t("次数")}
                </th>
                <th scope="col" className="w-[84px] px-2 py-1.5 text-right font-medium">
                  {t("操作")}
                </th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((entity) => {
                const key = entityKey(entity);
                const meta = getEntityMeta(entity.type);
                const selected = key === selectedKey;
                return (
                  <tr
                    key={key}
                    ref={(node) => {
                      if (node) rowRefs.current.set(key, node);
                      else rowRefs.current.delete(key);
                    }}
                    onClick={() => onSelectEntity(entity)}
                    className={cn(
                      'cursor-pointer border-b border-line/35 transition-colors hover:bg-white/[0.03]',
                      selected && 'bg-accent/[0.07] shadow-[inset_2px_0_0_0_#22d3ee]',
                    )}
                  >
                    <td className="px-3 py-1.5">
                      <span
                        className="inline-flex max-w-full items-center gap-1 rounded border px-1.5 py-0.5 text-[9.5px]"
                        style={{
                          color: meta.color,
                          backgroundColor: meta.background,
                          borderColor: meta.border,
                        }}
                      >
                        <span
                          className="h-1 w-1 shrink-0 rounded-full"
                          style={{ backgroundColor: meta.color }}
                        />
                        <span className="truncate">{t(meta.label)}</span>
                      </span>
                    </td>
                    <td className="px-3 py-1.5">
                      <span
                        className="block truncate font-mono text-[11px] text-ink/85"
                        title={entity.original}
                      >
                        {entity.original}
                      </span>
                    </td>
                    <td className="px-3 py-1.5">
                      <span className="block truncate font-mono text-[11px] text-accent">
                        {entity.placeholder}
                      </span>
                    </td>
                    <td className="px-2 py-1.5 text-right font-mono text-[11px] tabular-nums text-muted">
                      {entity.occurrences}
                    </td>
                    <td className="px-2 py-1.5 text-right">
                      <Button
                        variant="ghost"
                        size="sm"
                        title={t("把该实体原文复制到剪贴板")}
                        onClick={(event) => {
                          event.stopPropagation();
                          void handleRestore(entity);
                        }}
                      >
                        <RotateCcw className="h-3 w-3" />
                        {t("还原")}
                      </Button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

function TypeChip({
  active,
  label,
  count,
  color,
  onClick,
}: {
  active: boolean;
  label: string;
  count: number;
  color: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        'flex shrink-0 items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] transition-colors',
        active
          ? 'border-accent/45 bg-accent/10 text-ink'
          : 'border-line/70 text-muted hover:border-line hover:text-ink',
      )}
    >
      <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: color }} />
      {label}
      <span className="font-mono text-[9px] text-muted/60">{count}</span>
    </button>
  );
}

function EmptyMapping({ title, description }: { title: string; description: string }) {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-2 px-6 text-center">
      <Table2 className="h-4 w-4 text-muted/40" />
      <p className="text-[12px] text-ink/60">{title}</p>
      <p className="max-w-[360px] text-[10.5px] leading-relaxed text-muted/50">{description}</p>
    </div>
  );
}
