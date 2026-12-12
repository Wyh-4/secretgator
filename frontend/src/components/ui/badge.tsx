import type { HTMLAttributes } from 'react';
import { cn } from '../../lib/utils';

type BadgeVariant = 'default' | 'accent' | 'violet' | 'success' | 'danger' | 'warn';

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
}

const VARIANTS: Record<BadgeVariant, string> = {
  default: 'border-line bg-white/[0.04] text-muted',
  accent: 'border-accent/30 bg-accent/10 text-accent',
  violet: 'border-violet/30 bg-violet/10 text-violet',
  success: 'border-success/30 bg-success/10 text-success',
  danger: 'border-danger/30 bg-danger/10 text-danger',
  warn: 'border-warn/30 bg-warn/10 text-warn',
};

export function Badge({ className, variant = 'default', ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 font-mono text-[10px] leading-none tracking-wide',
        VARIANTS[variant],
        className,
      )}
      {...props}
    />
  );
}
