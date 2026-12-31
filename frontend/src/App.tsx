import { useEffect, useState } from 'react';
import defaultRawData from './data/defaultDashboardData.json';
import type { AppTab, DashboardData } from './types/cacheqos';
import { buildSummaryCsv, parseDashboardData, pickPrimaryRun } from './utils/cacheqos';
import { TopBar } from './components/TopBar';
import { OverviewView } from './components/OverviewView';
import { WritePressureView } from './components/WritePressureView';
import { EmbeddingBagView } from './components/EmbeddingBagView';
import { DiagnosticsView } from './components/DiagnosticsView';
import { UploadGateView } from './components/UploadGateView';
import { UploadJsonModal } from './components/UploadJsonModal';

interface ActiveDataset {
  data: DashboardData;
  label: string;
  isCustom: boolean;
}

export default function App() {
  // Always start on the Upload Gate so presenters upload dashboard_data.json live first.
  const [dataset, setDataset] = useState<ActiveDataset | null>(null);
  const [activeTab, setActiveTab] = useState<AppTab>('overview');
  const [selectedRunId, setSelectedRunId] = useState<string>('');
  const [uploadOpen, setUploadOpen] = useState(false);

  useEffect(() => {
    if (!dataset) return;
    if (!dataset.data.runs.some((r) => r.run_id === selectedRunId)) {
      setSelectedRunId(pickPrimaryRun(dataset.data.runs).run_id);
    }
  }, [dataset, selectedRunId]);

  const handleLoadData = (nextData: DashboardData, label: string, isCustom = true) => {
    setDataset({ data: nextData, label, isCustom });
    setSelectedRunId(pickPrimaryRun(nextData.runs).run_id);
    setActiveTab('overview');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleLoadBundledSample = (): DashboardData | null => {
    const parsed = parseDashboardData(defaultRawData);
    return parsed.ok ? parsed.data : null;
  };

  const handleResetDefault = () => {
    const sample = handleLoadBundledSample();
    if (sample) {
      handleLoadData(sample, 'Bundled FAST_DEMO', false);
    }
  };

  const handleClearToGate = () => {
    setDataset(null);
    setSelectedRunId('');
    setActiveTab('overview');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  if (!dataset) {
    return (
      <UploadGateView
        onConfirmOpen={(data, label) => {
          const isBundled = label.startsWith('Bundled FAST_DEMO');
          handleLoadData(data, label, !isBundled);
        }}
        onLoadBundledSample={handleLoadBundledSample}
      />
    );
  }

  const handleExportCsv = () => {
    const csv = buildSummaryCsv(dataset.data.runs);
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'cacheqos_summary.csv';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  const resolvedRunId = dataset.data.runs.some((r) => r.run_id === selectedRunId)
    ? selectedRunId
    : pickPrimaryRun(dataset.data.runs).run_id;

  return (
    <div className="min-h-screen flex flex-col bg-canvas text-ink animate-view-enter">
      <TopBar
        activeTab={activeTab}
        onTabChange={(tab) => {
          setActiveTab(tab);
          window.scrollTo({ top: 0, behavior: 'smooth' });
        }}
        onOpenUpload={() => setUploadOpen(true)}
      />

      <main className="flex-1 max-w-[1360px] w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 pb-12">
        {activeTab === 'overview' && (
          <OverviewView
            data={dataset.data}
            selectedRunId={resolvedRunId}
            onSelectRun={setSelectedRunId}
            onNavigateTab={setActiveTab}
            onExportCsv={handleExportCsv}
            dataSourceLabel={dataset.label}
          />
        )}
        {activeTab === 'write-pressure' && <WritePressureView data={dataset.data} />}
        {activeTab === 'embedding-bag' && <EmbeddingBagView data={dataset.data} />}
        {activeTab === 'diagnostics' && <DiagnosticsView data={dataset.data} />}
      </main>

      <footer className="border-t border-hairline bg-surface">
        <div className="max-w-[1360px] mx-auto px-4 sm:px-6 lg:px-8 py-5 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 text-xs text-ink-muted">
          <span>CacheQoS · Final-Year CSE Capstone Evaluation Suite</span>
          <span className="font-mono tabular-nums">
            Schema v{dataset.data.schema_version} · {dataset.label} · {dataset.data.summary.valid_rows.toLocaleString()} valid trials
          </span>
        </div>
      </footer>

      <UploadJsonModal
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onLoadData={(nextData, label) => handleLoadData(nextData, label, true)}
        onResetDefault={handleResetDefault}
        onClearToGate={handleClearToGate}
        isCustomLoaded={dataset.isCustom}
      />
    </div>
  );
}
