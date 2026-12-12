import { forwardRef, type ButtonHTMLAttributes } from 'react';
import { cn } from '../../lib/utils';

type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'violet';
type ButtonSize = 'sm' | 'md' | 'icon' | 'icon-sm';

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
}

const BASE =
  'no-drag inline-flex select-none items-center justify-center gap-1.5 whitespace-nowrap rounded-lg font-medium transition-all duration-150 active:translate-y-px focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/35 disabled:pointer-events-none disabled:opacity-40';

const VARIANTS: Record<ButtonVariant, string> = {
  primary:
    'bg-accent text-[#04262b] shadow-[inset_0_1px_0_rgba(255,255,255,0.25),0_2px_12px_-4px_rgba(34,211,238,0.55)] bg-gradient-to-b from-accent-soft/90 to-accent hover:brightness-110 hover:shadow-[inset_0_1px_0_rgba(255,255,255,0.3),0_4px_18px_-4px_rgba(34,211,238,0.7)]',
  secondary:
    'border border-line bg-elevated/70 text-ink hover:border-accent/40 hover:bg-accent/10 hover:text-white',
  ghost: 'text-muted hover:bg-white/[0.06] hover:text-ink',
  danger:
    'border border-danger/35 bg-danger/10 text-danger hover:border-danger/55 hover:bg-danger/20',
  violet:
    'bg-violet text-[#1b1035] shadow-[inset_0_1px_0_rgba(255,255,255,0.25),0_2px_14px_-4px_rgba(167,139,250,0.55)] bg-gradient-to-b from-violet-soft to-violet hover:brightness-110 hover:shadow-[inset_0_1px_0_rgba(255,255,255,0.3),0_4px_20px_-4px_rgba(167,139,250,0.7)]',
};

const SIZES: Record<ButtonSize, string> = {
  sm: 'h-7 px-2.5 text-[11px]',
  md: 'h-[34px] px-3.5 text-[12.5px]',
  icon: 'h-8 w-8',
  'icon-sm': 'h-7 w-7',
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { className, variant = 'secondary', size = 'md', type = 'button', ...props },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      className={cn(BASE, VARIANTS[variant], SIZES[size], className)}
      {...props}
    />
  );
});
