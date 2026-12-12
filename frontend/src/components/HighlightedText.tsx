import { useMemo, type CSSProperties } from 'react';
import type { RedactSpan } from '../lib/types';
import { cn, getEntityMeta } from '../lib/utils';

interface HighlightedTextProps {
  text: string;
  spans: RedactSpan[];
  onSpanClick?: (span: RedactSpan) => void;
}

interface Segment {
  text: string;
  span?: RedactSpan;
}

/**
 * Slices `redacted_text` strictly by the backend-supplied [start, end) indices.
 * No substring searching — an index mismatch must never silently hightlight
 * the wrong region.
 */
function buildSegments(text: string, spans: RedactSpan[]): Segment[] {
  const valid = spans
    .filter(
      (span) =>
        Number.isInteger(span.start) &&
        Number.isInteger(span.end) &&
        span.start >= 0 &&
        span.end > span.start &&
        span.end <= text.length,
    )
    .sort((a, b) => a.start - b.start || a.end - b.end);

  const segments: Segment[] = [];
  let cursor = 0;

  for (const span of valid) {
    if (span.start < cursor) continue;
    if (span.start > cursor) segments.push({ text: text.slice(cursor, span.start) });
    segments.push({ text: text.slice(span.start, span.end), span });
    cursor = span.end;
  }

  if (cursor < text.length) segments.push({ text: text.slice(cursor) });
  return segments;
}

export function HighlightedText({ text, spans, onSpanClick }: HighlightedTextProps) {
  const segments = useMemo(() => buildSegments(text, spans), [text, spans]);

  return (
    <div className="select-text whitespace-pre-wrap break-words font-mono text-[12.5px] leading-[1.8] text-ink/90">
      {segments.map((segment, index) => {
        if (!segment.span) {
          return <span key={`text-${index}`}>{segment.text}</span>;
        }

        const span = segment.span;
        const meta = getEntityMeta(span.type);
        const style: CSSProperties = {
          color: meta.color,
          backgroundColor: meta.background,
          borderBottomColor: meta.border,
        };

        return (
          <mark
            key={`span-${span.start}-${index}`}
            style={style}
            title={`${span.type} · ${span.placeholder}`}
            aria-label={`${span.type} · ${span.placeholder}`}
            role={onSpanClick ? 'button' : undefined}
            tabIndex={onSpanClick ? 0 : undefined}
            onClick={() => onSpanClick?.(span)}
            onKeyDown={(event) => {
              if (!onSpanClick) return;
              if (event.key === 'Enter' || event.key === ' ') {
                event.preventDefault();
                onSpanClick(span);
              }
            }}
            className={cn('dr-span', onSpanClick && 'cursor-pointer')}
          >
            {segment.text}
          </mark>
        );
      })}
    </div>
  );
}
