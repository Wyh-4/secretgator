import { cn } from '../../lib/utils';

export interface SwitchProps {
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
  disabled?: boolean;
  label: string;
}

export function Switch({ checked, onCheckedChange, disabled = false, label }: SwitchProps) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      title={label}
      disabled={disabled}
      onClick={() => onCheckedChange(!checked)}
      className={cn(
        'relative h-[16px] w-[30px] shrink-0 rounded-full border transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/35 disabled:cursor-not-allowed disabled:opacity-40',
        checked ? 'border-accent/55 bg-accent/25' : 'border-line bg-white/[0.05]',
      )}
    >
      <span
        className={cn(
          'absolute top-1/2 h-2.5 w-2.5 -translate-y-1/2 rounded-full transition-all duration-150',
          checked
            ? 'left-[15px] bg-accent shadow-[0_0_8px_rgba(34,211,238,0.8)]'
            : 'left-[3px] bg-muted',
        )}
      />
    </button>
  );
}
