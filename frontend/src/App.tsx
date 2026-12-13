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
import { ocrImage } from './lib/api';

export default function App() {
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
    toast({ variant: 'error', title: '脱敏失败', description: redact.error });
  }, [redact.error, toast]);

  useEffect(() => {
    if (!analyze.state.error) return;
    toast({
      variant: 'error',
      title: 'AI 分析失败',
      description: analyze.state.error.message,
    });
  }, [analyze.state.error, toast]);

  const closeSettings = useCallback(() => setSettingsOpen(false), []);

  const handleRedact = async (): Promise<void> => {
    if (!ready || !text.trim()) return;
    setSelectedKey(null);
    const response = await redact.redact(text, enableNer);
    if (!response) return;
    if (response.stats.total > 0) {
      toast({
        variant: 'success',
        title: '脱敏完成',
        description: `共处理 ${response.stats.total} 处敏感信息，耗时 ${response.stats.elapsed_ms} ms。`,
      });
    } else {
      toast({
        variant: 'info',
        title: '未发现敏感信息',
        description: '文本保持原样。可调整软隐私开关后重新尝试。',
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
          title: '本地引擎未就绪',
          description: '等状态灯变绿后再粘贴图片。',
        });
        return;
      }
      setOcrBusy(true);
      setOcrNote(null);
      try {
        const res = await ocrImage(dataUrl);
        const recognized = res.text.trim();
        if (!recognized) {
          toast({
            variant: 'info',
            title: '未识别到文字',
            description: '换一张更清晰、对比度更高的截图试试。',
          });
          return;
        }
        setText((prev) => (prev.trim() ? `${prev.replace(/\s+$/, '')}\n\n${recognized}` : recognized));
        redact.reset();
        analyze.clear();
        setOcrNote(
          `OCR 初稿已填入（${res.engine} · ${Math.round(res.elapsed_ms)} ms）。OCR 可能出错，请核对文字后再脱敏。`,
        );
        toast({
          variant: 'success',
          title: '图片识别完成',
          description: '文字已填入左侧，请人工核对后再脱敏。',
        });
      } catch (cause) {
        toast({
          variant: 'error',
          title: '图片识别失败',
          description: getErrorMessage(cause, '本地 OCR 失败，请重试。'),
        });
      } finally {
        setOcrBusy(false);
      }
    },
    [ready, toast, redact, analyze],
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
      title: '已停止分析',
      description: '已保留当前接收到的内容。',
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
            <p className="ocr-title">正在识别图片…</p>
            <p className="ocr-sub">本地 OCR · 图片不会离开这台电脑</p>
          </div>
        </div>
      ) : null}

      <SettingsDrawer open={settingsOpen} backendReady={ready} onClose={closeSettings} />
    </div>
  );
}
