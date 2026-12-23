import type { ReactNode } from 'react';
import { Languages, Minus, Square, X } from 'lucide-react';
import { useLocale, type Locale } from '../i18n';

export function LanguageOptions() {
  const { locale, setLocale } = useLocale();
  const options: { locale: Locale; label: string; description: string }[] = [
    { locale: 'zh-CN', label: '简体中文', description: 'Chinese' },
    { locale: 'en-US', label: 'English', description: '英语' },
  ];
  return (
    <div className="grid grid-cols-2 gap-2" role="group" aria-label="Language / 语言">
      {options.map((option) => (
        <button
          key={option.locale}
          type="button"
          lang={option.locale}
          aria-pressed={locale === option.locale}
          onClick={() => setLocale(option.locale)}
          className={locale === option.locale
            ? 'rounded-lg border border-accent bg-accent/10 px-4 py-3 text-left text-ink'
            : 'rounded-lg border border-line bg-panel/60 px-4 py-3 text-left text-muted hover:border-accent/60 hover:text-ink'}
        >
          <span className="block text-sm font-medium">{option.label}</span>
          <span className="mt-0.5 block text-xs text-muted/70">{option.description}</span>
        </button>
      ))}
    </div>
  );
}

export function LanguageGate({ children }: { children: ReactNode }) {
  const { locale } = useLocale();
  const controls = typeof window !== 'undefined' ? window.secretgator?.window : undefined;
  if (locale) return <>{children}</>;
  return (
    <main className="flex min-h-screen flex-col bg-canvas text-ink">
      <header className="drag-region flex h-11 shrink-0 items-center gap-2.5 border-b border-line bg-panel/85 px-3">
        <span className="logo-orb" aria-hidden="true" />
        <span className="font-semibold tracking-tight">SecretGator</span>
        {controls ? (
          <div className="no-drag ml-auto flex items-center gap-1">
            <button type="button" aria-label="Minimize / 最小化" onClick={() => controls.minimize?.()} className="rounded p-2 hover:bg-white/10">
              <Minus className="h-3.5 w-3.5" />
            </button>
            <button type="button" aria-label="Maximize / 最大化" onClick={() => controls.toggleMaximize ? controls.toggleMaximize() : controls.maximize?.()} className="rounded p-2 hover:bg-white/10">
              <Square className="h-3 w-3" />
            </button>
            <button type="button" aria-label="Close / 关闭" onClick={() => controls.close?.()} className="rounded p-2 hover:bg-danger/15">
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        ) : null}
      </header>
      <div className="flex flex-1 items-center justify-center px-6 py-6">
        <section className="w-full max-w-md rounded-2xl border border-line bg-panel p-7 shadow-drawer">
          <Languages className="mb-3 h-5 w-5 text-accent" aria-hidden="true" />
          <h1 className="text-xl font-semibold">选择语言 / Choose a language</h1>
          <p className="mb-5 mt-2 text-sm text-muted">之后可在设置中更改。 / You can change this in Settings later.</p>
          <LanguageOptions />
        </section>
      </div>
    </main>
  );
}
