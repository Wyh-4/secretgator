import { useLocale } from './i18n';
import { useCallback, useEffect, useState } from 'react';
import { AnalyzePanel } from './components/AnalyzePanel';
import { InsightDock } from './components/InsightDock';
import { MappingPanel } from './components/MappingPanel';
import { OriginalPanel } from './components/OriginalPanel';
import { ResultPanel } from './components/ResultPanel';
import { SettingsDrawer } from './components/SettingsDrawer';
import { TitleBar } from './components/TitleBar';
import { useToast } from './components/ui/toast';
import { FALLBACK_MAX_TEXT_LENGTH, SAMPLE_TEXT } from './lib/constants';
import type { DockTab, Entity, RedactSpan } from './lib/types';
import { useAnalyze } from './lib/useAnalyze';
import { useBackendHealth } from './lib/useBackendHealth';
import { useRedact } from './lib/useRedact';
import { entityKey, getErrorMessage } from './lib/utils';
import { extractFile, ocrImage } from './lib/api';

export default function App() {
  const { t } = useLocale();
  const { toast } = useToast();
  const backend = useBackendHealth();

  const [text, setText] = useState('');
  const [enableNer, setEnableNer] = useState(true);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [dockOpen, setDockOpen] = useState(false);
  const [dockTab, setDockTab] = useState<DockTab>('mapping');
  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const [instruction, setInstruction] = useState('');
  const [ocrBusy, setOcrBusy] = useState(false);
  const [busyText, setBusyText] = useState(t("正在处理…"));
  const [ocrNote, setOcrNote] = useState<string | null>(null);

  const redact = useRedact(text);
  const analyze = useAnalyze();

  const ready = backend.status === 'ready';
  const maxLength = backend.health?.max_text_length ?? FALLBACK_MAX_TEXT_LENGTH;
  const result = redact.data;
  const analysisSnapshotStale =
    analyze.state.snapshot !== null && analyze.state.snapshot !== (result?.redacted_text ?? null);

  useEffect(() => {
    if (!redact.error) return;
    toast({ variant: 'error', title: t("脱敏失败"), description: redact.error });
  }, [redact.error, toast, t]);

  useEffect(() => {
    if (!analyze.state.error) return;
    toast({
      variant: 'error',
      title: t("AI 分析失败"),
      description: analyze.state.error.message,
    });
  }, [analyze.state.error, toast, t]);

  const closeSettings = useCallback(() => setSettingsOpen(false), []);

  const handleRedact = async (): Promise<void> => {
    if (!ready || !text.trim()) return;
    setSelectedKey(null);
    const response = await redact.redact(text, enableNer);
    if (!response) return;
    if (response.stats.total > 0) {
      toast({
        variant: 'success',
        title: t("脱敏完成"),
        description: t('共处理 {count} 处敏感信息，耗时 {ms} ms。', { count: response.stats.total, ms: response.stats.elapsed_ms }),
      });
    } else {
      toast({
        variant: 'info',
        title: t("未发现敏感信息"),
        description: t("文本保持原样。可调整软隐私开关后重新尝试。"),
      });
    }
  };

  const handleClear = (): void => {
    setText('');
    setSelectedKey(null);
    redact.reset();
    analyze.clear();
    setDockOpen(false);
  };

  const handleSample = (): void => {
    if (!ready) return;
    setText(SAMPLE_TEXT);
    setSelectedKey(null);
    redact.reset();
    analyze.clear();
  };


  const handleImagePaste = useCallback(
    async (dataUrl: string): Promise<void> => {
      if (!ready) {
        toast({
          variant: 'error',
          title: t("本地引擎未就绪"),
          description: t("等状态灯变绿后再粘贴图片。"),
        });
        return;
      }
      setOcrBusy(true);
      setBusyText(t("正在识别图片…"));
      setOcrNote(null);
      try {
        const res = await ocrImage(dataUrl);
        const recognized = res.text.trim();
        if (!recognized) {
          toast({
            variant: 'info',
            title: t("未识别到文字"),
            description: t("换一张更清晰、对比度更高的截图试试。"),
          });
          return;
        }
        setText((prev) => (prev.trim() ? `${prev.replace(/\s+$/, '')}\n\n${recognized}` : recognized));
        redact.reset();
        analyze.clear();
        setOcrNote(
          t('OCR 初稿已填入（{engine} · {ms} ms）。OCR 可能出错，请核对文字后再脱敏。', { engine: res.engine, ms: Math.round(res.elapsed_ms) }),
        );
        toast({
          variant: 'success',
          title: t("图片识别完成"),
          description: t("文字已填入左侧，请人工核对后再脱敏。"),
        });
      } catch (cause) {
        toast({
          variant: 'error',
          title: t("图片识别失败"),
          description: getErrorMessage(cause, t("本地 OCR 失败，请重试。")),
        });
      } finally {
        setOcrBusy(false);
      }
    },
    [ready, toast, redact, analyze, t],
  );


  const handleFilePicked = useCallback(
    async (file: File): Promise<void> => {
      if (!ready) {
        toast({ variant: 'error', title: t("本地引擎未就绪"), description: t("等状态灯变绿后再上传文件。") });
        return;
      }
      if (!/\.(pdf|docx|txt|md|markdown)$/i.test(file.name)) {
        toast({
          variant: 'error',
          title: t("不支持的文件类型"),
          description: t("支持 PDF、Word (.docx)、TXT、Markdown；旧版 .doc 请先另存为 .docx。"),
        });
        return;
      }
      if (file.size > 20 * 1024 * 1024) {
        toast({ variant: 'error', title: t("文件过大"), description: t("单文件上限 20 MB，请拆分后再上传。") });
        return;
      }
      setOcrBusy(true);
      setBusyText(t("正在解析文档…"));
      setOcrNote(null);
      try {
        const dataUrl = await new Promise<string>((resolve, reject) => {
          const reader = new FileReader();
          reader.onload = () => resolve(typeof reader.result === 'string' ? reader.result : '');
          reader.onerror = () => reject(reader.error ?? new Error(t("文件读取失败")));
          reader.readAsDataURL(file);
        });
        const res = await extractFile(file.name, dataUrl);
        const extracted = res.text.trim();
        if (!extracted) {
          toast({ variant: 'info', title: t("没有提取到文字"), description: t("这个文件可能是纯图片或受保护的内容。") });
          return;
        }
        setText((prev) => (prev.trim() ? `${prev.replace(/\s+$/, '')}\n\n${extracted}` : extracted));
        redact.reset();
        analyze.clear();
        const detail = [
          res.pages ? t('{count} 页', { count: res.pages }) : '',
          res.ocr_pages ? t('{count} 页走了 OCR', { count: res.ocr_pages }) : '',
          res.warning,
        ]
          .filter(Boolean)
          .join(' · ');
        setOcrNote(
          t('已从 {filename} 提取 {count} 字{detail}。请核对文字后再脱敏。', {
            filename: res.filename, count: res.chars.toLocaleString(), detail: detail ? `（${detail}）` : '',
          }),
        );
        toast({
          variant: 'success',
          title: t("文件解析完成"),
          description: t('{format} · {count} 字已填入左侧。', { format: res.format, count: res.chars.toLocaleString() }),
        });
      } catch (cause) {
        toast({
          variant: 'error',
          title: t("文件解析失败"),
          description: getErrorMessage(cause, t("无法解析该文件，请确认格式后重试。")),
        });
      } finally {
        setOcrBusy(false);
      }
    },
    [ready, toast, redact, analyze, t],
  );

  const handleSelectEntity = (entity: Entity): void => {
    setSelectedKey(entityKey(entity));
  };

  const handleLocateSpan = (span: RedactSpan): void => {
    setSelectedKey(entityKey({ type: span.type, placeholder: span.placeholder }));
    setDockTab('mapping');
    setDockOpen(true);
  };

  const handleToggleMapping = (): void => {
    if (dockOpen && dockTab === 'mapping') {
      setDockOpen(false);
      return;
    }
    setDockTab('mapping');
    setDockOpen(true);
  };

  const handleDockTabChange = (tab: DockTab): void => {
    setDockTab(tab);
    setDockOpen(true);
  };

  const handleAnalyze = (): void => {
    if (!result) return;
    if (analyze.state.status === 'streaming') {
      setDockTab('analyze');
      setDockOpen(true);
      return;
    }
    if (!ready || redact.isStale) return;
    setDockTab('analyze');
    setDockOpen(true);
    void analyze.start(result.redacted_text, instruction.trim() || undefined);
  };

  const handleStopAnalysis = (): void => {
    analyze.stop();
    toast({
      variant: 'info',
      title: t("已停止分析"),
      description: t("已保留当前接收到的内容。"),
    });
  };

  const handleClearAnalysis = (): void => {
    analyze.clear();
  };

  const analyzing = analyze.state.status === 'streaming';

  return (
    <div className="flex h-screen min-h-0 flex-col overflow-hidden bg-canvas text-ink">
      <TitleBar
        status={backend.status}
        version={backend.health?.version}
        onOpenSettings={() => setSettingsOpen(true)}
        onRetry={backend.retry}
      />

      <main className="workspace min-h-0 flex-1 overflow-hidden">
        <OriginalPanel
          value={text}
          maxLength={maxLength}
          onChange={setText}
          onClear={handleClear}
          onSample={handleSample}
          onRedact={() => {
            void handleRedact();
          }}
          onRetry={backend.retry}
          redacting={redact.isLoading}
          enableNer={enableNer}
          onEnableNerChange={setEnableNer}
          backendStatus={backend.status}
          backendError={backend.error}
          ocrBusy={ocrBusy}
          ocrNote={ocrNote}
          onDismissOcrNote={() => setOcrNote(null)}
          onImagePaste={(dataUrl) => {
            void handleImagePaste(dataUrl);
          }}
          onFilePicked={(file) => {
            void handleFilePicked(file);
          }}
        />

        <ResultPanel
          data={result}
          stale={redact.isStale}
          error={redact.error}
          backendStatus={backend.status}
          analyzing={analyzing}
          mappingOpen={dockOpen && dockTab === 'mapping'}
          onAnalyze={handleAnalyze}
          onToggleMapping={handleToggleMapping}
          onLocateSpan={handleLocateSpan}
        />
      </main>

      <InsightDock
        open={dockOpen}
        tab={dockTab}
        mappingCount={result?.entities.length ?? 0}
        analyzeStatus={analyze.state.status}
        onTabChange={handleDockTabChange}
        onClose={() => setDockOpen(false)}
      >
        {dockTab === 'mapping' ? (
          <MappingPanel
            entities={result?.entities ?? []}
            stale={redact.isStale}
            selectedKey={selectedKey}
            onSelectEntity={handleSelectEntity}
          />
        ) : (
          <AnalyzePanel
            state={analyze.state}
            snapshotStale={analysisSnapshotStale}
            disabled={!result || redact.isStale || !ready}
            instruction={instruction}
            onInstructionChange={setInstruction}
            onStart={handleAnalyze}
            onStop={handleStopAnalysis}
            onClear={handleClearAnalysis}
          />
        )}
      </InsightDock>

      {ocrBusy ? (
        <div className="ocr-overlay" role="status" aria-live="polite">
          <div className="ocr-card">
            <div className="ocr-ring" aria-hidden="true"><span /></div>
            <p className="ocr-title">{busyText}</p>
            <p className="ocr-sub">{t("全部在本机处理 · 文件不会离开这台电脑")}</p>
          </div>
        </div>
      ) : null}

      <SettingsDrawer open={settingsOpen} backendReady={ready} onClose={closeSettings} />
    </div>
  );
}
