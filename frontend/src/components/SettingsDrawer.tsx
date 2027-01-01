import { useLocale } from '../i18n';
import { useEffect, useState, type ReactNode } from 'react';
import {
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  Languages,
  Loader2,
  Lock,
  Plug,
  Save,
  Server,
  TriangleAlert,
  X,
  XCircle,
} from 'lucide-react';
import { fetchConfig, testConfig, updateConfig } from '../lib/api';
import { KEY_SOURCE_LABEL } from '../lib/constants';
import type { ConfigUpdatePayload, ConfigView, ConnectionTestResult } from '../lib/types';
import { cn, getErrorMessage } from '../lib/utils';
import { Badge } from './ui/badge';
import { Button } from './ui/button';
import { Input } from './ui/input';
import { Skeleton } from './ui/skeleton';
import { useToast } from './ui/toast';
import { LanguageOptions } from './LanguageOptions';

interface SettingsDrawerProps {
  open: boolean;
  backendReady: boolean;
  onClose: () => void;
}

export function SettingsDrawer({ open, backendReady, onClose }: SettingsDrawerProps) {
  const { t } = useLocale();
  const { toast } = useToast();
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [reloadNonce, setReloadNonce] = useState(0);
  const [config, setConfig] = useState<ConfigView | null>(null);
  const [baseUrl, setBaseUrl] = useState('');
  const [model, setModel] = useState('');
  const [apiKey, setApiKey] = useState('');
  const [showKey, setShowKey] = useState(false);
  const [clearKey, setClearKey] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<ConnectionTestResult | null>(null);

  useEffect(() => {
    if (!open || !backendReady) return undefined;
    let cancelled = false;
    setLoading(true);
    setLoadError(null);
    fetchConfig()
      .then((next) => {
        if (cancelled) return;
        setConfig(next);
        setBaseUrl(next.base_url ?? '');
        setModel(next.model ?? '');
        setApiKey('');
        setShowKey(false);
        setClearKey(false);
        setTestResult(null);
      })
      .catch((cause: unknown) => {
        if (cancelled) return;
        setConfig(null);
        setLoadError(getErrorMessage(cause, t("读取本地配置失败。")));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [open, backendReady, reloadNonce]);

  useEffect(() => {
    if (!open) return undefined;
    const handler = (event: KeyboardEvent): void => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [open, onClose]);

  const handleSave = async (): Promise<void> => {
    if (!config || saving) return;
    setSaving(true);
    try {
      const payload: ConfigUpdatePayload = {};
      const trimmedBase = baseUrl.trim();
      const trimmedModel = model.trim();
      if (trimmedBase) payload.base_url = trimmedBase;
      if (trimmedModel) payload.model = trimmedModel;
      if (apiKey.trim()) payload.api_key = apiKey.trim();
      if (clearKey) payload.clear_api_key = true;

      const next = await updateConfig(payload);
      setConfig(next);
      setBaseUrl(next.base_url ?? '');
      setModel(next.model ?? '');
      setApiKey('');
      setShowKey(false);
      setClearKey(false);
      setTestResult(null);
      toast({
        variant: 'success',
        title: t("配置已保存"),
        description: t("连接配置只保存在本机，不会上传。"),
      });
    } catch (cause) {
      toast({
        variant: 'error',
        title: t("保存失败"),
        description: getErrorMessage(cause, t("写入本地配置失败。")),
      });
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async (): Promise<void> => {
    if (testing) return;
    setTesting(true);
    setTestResult(null);
    try {
      const result = await testConfig({
        base_url: baseUrl.trim() || undefined,
        model: model.trim() || undefined,
        api_key: apiKey.trim() || undefined,
      });
      setTestResult(result);
    } catch (cause) {
      setTestResult({ ok: false, message: getErrorMessage(cause, t("连接测试失败。")) });
    } finally {
      setTesting(false);
    }
  };

  const fieldsDisabled = !backendReady || loading || saving || !config;
  const saveDisabled = !backendReady || loading || saving || !config;
  const testDisabled = !backendReady || loading || testing || saving || !config;
  const apiKeyPlaceholder = config?.has_api_key
    ? t('已保存{hint}（留空则不修改）', { hint: config.key_hint ? ` ${config.key_hint}` : '' })
    : t("sk-...（仅保存在本机）");

  return (
    <>
      <div
        className={cn(
          'fixed inset-0 z-40 bg-black/60 backdrop-blur-[2px] transition-opacity duration-200',
          open ? 'opacity-100' : 'pointer-events-none opacity-0',
        )}
        onClick={onClose}
        aria-hidden="true"
      />

      <aside
        role="dialog"
        aria-modal="true"
        aria-label={t("设置")}
        aria-hidden={!open}
        className={cn(
          'fixed right-0 top-0 z-50 flex h-full w-[min(440px,100vw)] flex-col border-l border-line bg-panel shadow-drawer transition-transform duration-300 ease-swift',
          open ? 'translate-x-0' : 'translate-x-full',
        )}
      >
        <header className="flex h-14 shrink-0 items-center gap-2.5 border-b border-line px-4">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-canvas/60">
            <Server className="h-4 w-4 text-accent" />
          </div>
          <div className="min-w-0">
            <h2 className="text-[13px] font-semibold text-ink">{t("设置")}</h2>
            <p className="font-mono text-[9px] tracking-[0.16em] text-muted/55">
              {t("BYOK · 仅存本机")}
            </p>
          </div>
          <Button
            variant="ghost"
            size="icon"
            className="ml-auto"
            onClick={onClose}
            aria-label={t("关闭设置")}
            title={t("关闭设置")}
          >
            <X className="h-4 w-4" />
          </Button>
        </header>

        <div className="min-h-0 flex-1 space-y-5 overflow-y-auto p-4">
          <section className="space-y-3">
            <SectionTitle icon={<Languages className="h-3.5 w-3.5" />} title={t("界面语言")} />
            <LanguageOptions />
          </section>
          {!backendReady ? (
            <div className="rounded-lg border border-warn/25 bg-warn/[0.06] px-3 py-2.5 text-[11px] leading-relaxed text-warn/90">
              {t("本地引擎未就绪，暂时无法读取或保存配置。请等待健康检查通过后再试。")}
            </div>
          ) : null}

          {backendReady && loading ? (
            <div className="space-y-4">
              <Skeleton className="h-4 w-24" />
              <Skeleton className="h-9 w-full" />
              <Skeleton className="h-9 w-full" />
              <Skeleton className="h-4 w-20" />
              <Skeleton className="h-9 w-full" />
              <Skeleton className="h-7 w-28" />
            </div>
          ) : null}

          {backendReady && !loading && loadError ? (
            <div className="space-y-2 rounded-lg border border-danger/30 bg-danger/[0.08] p-3">
              <p className="break-words text-[11px] leading-relaxed text-danger">
                {t("读取配置失败 ·")} {t(loadError)}
              </p>
              <Button
                variant="danger"
                size="sm"
                onClick={() => setReloadNonce((value) => value + 1)}
              >
                {t("重新读取")}
              </Button>
            </div>
          ) : null}

          {backendReady && !loading && !loadError && config ? (
            <>
              {!config.encrypted ? (
                <div className="flex items-start gap-2 rounded-lg border border-danger/35 bg-danger/[0.08] p-3 text-[11px] leading-relaxed text-danger">
                  <TriangleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  <span>
                    {t("当前系统未启用加密存储，API Key 将以明文保存在本机配置文件中。请限制此电脑的访问权限，避免密钥泄露。")}
                  </span>
                </div>
              ) : null}

              <section className="space-y-3">
                <SectionTitle icon={<Server className="h-3.5 w-3.5" />} title={t("连接配置")} hint={t("OpenAI 兼容接口")} />

                <Field
                  label="Base URL"
                  htmlFor="settings-base-url"
                  hint={t("例如 https://api.openai.com/v1 或 https://api.deepseek.com/v1")}
                >
                  <div className="relative">
                    <Server className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted/45" />
                    <Input
                      id="settings-base-url"
                      value={baseUrl}
                      onChange={(event) => setBaseUrl(event.target.value)}
                      disabled={fieldsDisabled}
                      placeholder="https://api.openai.com/v1"
                      spellCheck={false}
                      autoComplete="off"
                      className="pl-8 font-mono text-[11.5px]"
                    />
                  </div>
                </Field>

                <Field
                  label="Model"
                  htmlFor="settings-model"
                  hint={t("模型名以服务商为准，例如 gpt-4o-mini / deepseek-chat / qwen-plus")}
                >
                  <Input
                    id="settings-model"
                    value={model}
                    onChange={(event) => setModel(event.target.value)}
                    disabled={fieldsDisabled}
                    placeholder="gpt-4o-mini"
                    spellCheck={false}
                    autoComplete="off"
                    className="font-mono text-[11.5px]"
                  />
                </Field>
              </section>

              <section className="space-y-2.5">
                <div className="flex items-center gap-2">
                  <SectionTitle icon={<KeyRound className="h-3.5 w-3.5" />} title="API Key" />
                  {config.has_api_key ? (
                    <Badge variant="success">{t("已保存")}</Badge>
                  ) : (
                    <Badge>{t("未配置")}</Badge>
                  )}
                  <span className="ml-auto text-[9.5px] text-muted/50">
                    {t("来源：")}{t(KEY_SOURCE_LABEL[config.key_source] ?? config.key_source)}
                  </span>
                </div>

                <div className="relative">
                  <Lock className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted/45" />
                  <Input
                    type={showKey ? 'text' : 'password'}
                    value={apiKey}
                    onChange={(event) => setApiKey(event.target.value)}
                    disabled={fieldsDisabled}
                    placeholder={apiKeyPlaceholder}
                    spellCheck={false}
                    autoComplete="off"
                    className="pl-8 pr-9 font-mono text-[11.5px]"
                    aria-label="API Key"
                  />
                  <button
                    type="button"
                    onClick={() => setShowKey((value) => !value)}
                    disabled={fieldsDisabled}
                    aria-label={showKey ? t("隐藏 API Key") : t("显示 API Key")}
                    title={showKey ? t("隐藏") : t("显示")}
                    className="absolute right-1 top-1/2 flex h-6 w-6 -translate-y-1/2 items-center justify-center rounded text-muted/60 transition-colors hover:bg-white/[0.06] hover:text-ink disabled:opacity-40"
                  >
                    {showKey ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                  </button>
                </div>

                {config.has_api_key && !clearKey ? (
                  <button
                    type="button"
                    onClick={() => setClearKey(true)}
                    disabled={fieldsDisabled}
                    className="text-[10px] text-danger/70 underline decoration-danger/30 underline-offset-2 transition-colors hover:text-danger disabled:opacity-40"
                  >
                    {t("清除已保存的密钥")}
                  </button>
                ) : null}

                {clearKey ? (
                  <div className="flex items-center gap-2 rounded-md border border-danger/25 bg-danger/[0.06] px-2 py-1.5 text-[10px] text-danger">
                    {t("保存后将删除本机已保存的密钥")}
                    <button
                      type="button"
                      onClick={() => setClearKey(false)}
                      className="ml-auto underline decoration-danger/40 underline-offset-2 hover:text-danger/80"
                    >
                      {t("撤销")}
                    </button>
                  </div>
                ) : null}

                <p className="text-[10px] leading-relaxed text-muted/55">
                  {t("密钥由本地引擎保存，只在发起分析或测试连接时使用，绝不写入日志。留空表示保持现有密钥不变。")}
                </p>
              </section>

              <section className="space-y-2">
                <Button
                  variant="secondary"
                  size="md"
                  onClick={() => void handleTest()}
                  disabled={testDisabled}
                  className="w-full"
                >
                  {testing ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Plug className="h-3.5 w-3.5" />
                  )}
                  {testing ? t("测试中…") : t("测试连接")}
                </Button>

                {testResult ? (
                  <div
                    className={cn(
                      'flex items-start gap-2 rounded-lg border px-3 py-2 text-[11px]',
                      testResult.ok
                        ? 'border-success/30 bg-success/[0.08] text-success'
                        : 'border-danger/30 bg-danger/[0.08] text-danger',
                    )}
                    role="status"
                  >
                    {testResult.ok ? (
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                    ) : (
                      <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                    )}
                    <div className="min-w-0 flex-1">
                      <p className="break-words leading-relaxed">{t(testResult.message)}</p>
                      {typeof testResult.latency_ms === 'number' ? (
                        <p className="mt-0.5 font-mono text-[9.5px] opacity-70">
                          {t("耗时")} {testResult.latency_ms} ms
                        </p>
                      ) : null}
                    </div>
                  </div>
                ) : null}
              </section>

              <div className="space-y-1 rounded-lg border border-line/70 bg-canvas/30 p-3 text-[10px] leading-relaxed text-muted/55">
                <p>{t("密钥来源：")}{t(KEY_SOURCE_LABEL[config.key_source] ?? config.key_source)}</p>
                <p>
                  {t("存储加密：")}
                  <span className={config.encrypted ? 'text-success/80' : 'text-danger'}>
                    {config.encrypted ? t("已启用（系统级加密）") : t("未启用（明文存储）")}
                  </span>
                </p>
                <p className="font-mono text-[9px] tracking-wide text-muted/35">
                  127.0.0.1 · LOCAL ONLY
                </p>
              </div>
            </>
          ) : null}
        </div>

        <footer className="flex shrink-0 items-center gap-2 border-t border-line px-4 py-3">
          <Button
            variant="primary"
            size="md"
            onClick={() => void handleSave()}
            disabled={saveDisabled}
          >
            {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
            {saving ? t("保存中…") : t("保存配置")}
          </Button>
          <Button variant="ghost" size="md" onClick={onClose}>
            {t("关闭")}
          </Button>
          <span className="ml-auto font-mono text-[9px] tracking-wide text-muted/35">
            LOCAL
          </span>
        </footer>
      </aside>
    </>
  );
}

function SectionTitle({
  icon,
  title,
  hint,
}: {
  icon: ReactNode;
  title: string;
  hint?: string;
}) {
  return (
    <div className="flex items-center gap-1.5">
      <span className="text-accent/80">{icon}</span>
      <h3 className="text-[11px] font-medium text-ink">{title}</h3>
      {hint ? <span className="truncate text-[9.5px] text-muted/45">{hint}</span> : null}
    </div>
  );
}

function Field({
  label,
  htmlFor,
  hint,
  children,
}: {
  label: string;
  htmlFor: string;
  hint?: string;
  children: ReactNode;
}) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={htmlFor} className="block text-[10.5px] text-muted">
        {label}
      </label>
      {children}
      {hint ? <p className="text-[9.5px] leading-relaxed text-muted/45">{hint}</p> : null}
    </div>
  );
}
