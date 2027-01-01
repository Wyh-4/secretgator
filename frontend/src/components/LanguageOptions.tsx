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
