import { useRef, useState, type ChangeEvent, type DragEvent } from 'react';
import {
  ArrowRight,
  CheckCircle2,
  Cpu,
  Database,
  FileJson,
  Layers,
  ShieldCheck,
  Upload,
  X,
} from 'lucide-react';
import type { DashboardData } from '../types/cacheqos';
import { FAMILY_LABELS, parseDashboardData, pickPrimaryRun } from '../utils/cacheqos';

interface UploadGateViewProps {
  onConfirmOpen: (data: DashboardData, label: string) => void;
  onLoadBundledSample: () => DashboardData | null;
}

interface VerifiedPayload {
  data: DashboardData;
  label: string;
}

export function UploadGateView({ onConfirmOpen, onLoadBundledSample }: UploadGateViewProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [showPaste, setShowPaste] = useState(false);
  const [pastedText, setPastedText] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [verified, setVerified] = useState<VerifiedPayload | null>(null);

  const processJsonText = (rawText: string, sourceLabel: string) => {
    setError(null);
    let parsed: unknown;
    try {
      parsed = JSON.parse(rawText);
    } catch (err) {
      setError(`Invalid JSON syntax: ${err instanceof Error ? err.message : 'parse error'}`);
      return;
    }
    const result = parseDashboardData(parsed);
    if (!result.ok) {
      setError(result.error);
      return;
    }
    setVerified({ data: result.data, label: sourceLabel });
    setPastedText('');
    setShowPaste(false);
  };

  const handleFile = async (file: File | undefined) => {
    if (!file) return;
    try {
      const text = await file.text();
      processJsonText(text, file.name);
    } catch {
      setError('Could not read the selected file. Please try again.');
    }
  };

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    void handleFile(e.target.files?.[0]);
    e.target.value = '';
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragging(false);
    void handleFile(e.dataTransfer.files?.[0]);
  };

  const handlePreviewSample = () => {
    setError(null);
    const sample = onLoadBundledSample();
    if (!sample) {
      setError('Bundled sample dataset could not be validated.');
      return;
    }
    setVerified({ data: sample, label: 'Bundled FAST_DEMO (dashboard_data.json)' });
  };

  const uniqueFamilies = verified
    ? Array.from(new Set(verified.data.runs.map((r) => FAMILY_LABELS[r.family] || r.family)))
    : [];

  const uniqueSeeds = verified
    ? Array.from(
        new Set(
          verified.data.runs
            .map((r) => r.metadata.seed)
            .filter((s): s is number => s !== undefined && s !== null)
        )
      ).sort((a, b) => a - b)
    : [];

  const primaryRun = verified ? pickPrimaryRun(verified.data.runs) : null;
  const minOverlap = verified
    ? Math.min(
        ...verified.data.runs
          .map((r) => r.policies.BOTH_CS.overlap_min_pct)
          .filter((v): v is number => v !== undefined && v !== null)
      )
    : null;

  return (
    <div className="min-h-screen flex flex-col bg-canvas text-ink">
      {/* Minimal 2-zone header for focused upload stage */}
      <header className="border-b border-hairline bg-surface">
        <div className="max-w-[1360px] mx-auto px-4 sm:px-6 lg:px-8 h-14 flex items-center justify-between gap-4">
          <div className="font-display text-lg font-bold tracking-tight text-ink whitespace-nowrap">
            CacheQoS
          </div>
          <span className="font-mono text-xs text-ink-muted whitespace-nowrap">
            Schema v1.0 · CUDA sm_75 Workbench
          </span>
        </div>
      </header>

      {/* Main Upload Hero */}
      <main className="flex-1 flex items-center">
        <div className="max-w-[1360px] w-full mx-auto px-4 sm:px-6 lg:px-8 py-12 lg:py-16">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-14 items-center">
            {/* Left Column: Project framing */}
            <div className="lg:col-span-6 space-y-6">
              <div>
                <p className="font-mono text-xs text-accent font-medium mb-3">
                  Final-Year CSE Capstone · GPU L2 Cache Isolation
                </p>
                <h1 className="font-display text-4xl sm:text-5xl font-bold tracking-tight text-ink leading-[1.08]">
                  Upload Experiment Output to Launch Results
                </h1>
                <p className="text-base text-ink-secondary mt-5 max-w-xl leading-relaxed">
                  Import a <span className="font-mono text-sm text-ink">dashboard_data.json</span> export from the Colab CUDA benchmark suite to validate trial integrity and inspect L2 eviction hints (<span className="font-mono text-sm text-ink">LDG.E.EF.SYS</span> / <span className="font-mono text-sm text-ink">STG.E.EF.SYS</span>) interactively.
                </p>
              </div>

              {/* Clean 3-step presentation flow */}
              <div className="pt-6 border-t border-hairline grid grid-cols-1 sm:grid-cols-3 gap-5">
                <div>
                  <div className="flex items-center gap-2 text-xs font-semibold text-ink">
                    <FileJson className="w-3.5 h-3.5 text-accent shrink-0" aria-hidden="true" />
                    <span>1. Upload JSON</span>
                  </div>
                  <p className="text-xs text-ink-muted mt-1.5 leading-relaxed">
                    Load any <span className="font-mono">FAST_DEMO</span> or <span className="font-mono">FULL_CONFIRM</span> run live.
                  </p>
                </div>

                <div>
                  <div className="flex items-center gap-2 text-xs font-semibold text-ink">
                    <ShieldCheck className="w-3.5 h-3.5 text-pol-load shrink-0" aria-hidden="true" />
                    <span>2. Audit Trials</span>
                  </div>
                  <p className="text-xs text-ink-muted mt-1.5 leading-relaxed">
                    Verifies schema, rejected rows, seeds, and SM overlap.
                  </p>
                </div>

                <div>
                  <div className="flex items-center gap-2 text-xs font-semibold text-ink">
                    <Layers className="w-3.5 h-3.5 text-ink shrink-0" aria-hidden="true" />
                    <span>3. Present Results</span>
                  </div>
                  <p className="text-xs text-ink-muted mt-1.5 leading-relaxed">
                    Unlocks all 4 views, L2 model, and CSV export.
                  </p>
                </div>
              </div>
            </div>

            {/* Right Column: Interactive Upload Dropzone / Verification Card */}
            <div className="lg:col-span-6">
              {!verified ? (
                <div className="bg-surface border border-hairline rounded-2xl shadow-sm overflow-hidden">
                  <div className="px-6 py-4 border-b border-hairline flex items-center justify-between gap-4">
                    <div>
                      <h2 className="font-display text-base font-semibold text-ink">
                        Load Colab Benchmark Export
                      </h2>
                      <p className="text-xs text-ink-muted mt-0.5">
                        Results remain hidden until a valid dataset is uploaded
                      </p>
                    </div>
                    <Database className="w-4 h-4 text-ink-muted shrink-0" aria-hidden="true" />
                  </div>

                  <div className="p-6 space-y-5">
                    <input
                      ref={fileInputRef}
                      type="file"
                      accept="application/json,.json"
                      onChange={handleFileChange}
                      className="hidden"
                      aria-label="Choose dashboard JSON file"
                    />

                    {/* Drag-and-Drop Zone */}
                    <div
                      onDragOver={(e) => {
                        e.preventDefault();
                        setDragging(true);
                      }}
                      onDragLeave={() => setDragging(false)}
                      onDrop={handleDrop}
                      className={`rounded-xl border-2 border-dashed px-6 py-10 text-center transition-colors ${
                        dragging
                          ? 'border-accent bg-blue-50/70'
                          : 'border-hairline-strong bg-canvas hover:border-accent/60 hover:bg-blue-50/20'
                      }`}
                    >
                      <div className="w-12 h-12 rounded-xl bg-blue-50 border border-blue-100 flex items-center justify-center mx-auto mb-4">
                        <Upload className="w-5 h-5 text-accent" aria-hidden="true" />
                      </div>
                      <p className="font-display text-base font-semibold text-ink">
                        Drop <span className="font-mono text-sm">dashboard_data.json</span> here
                      </p>
                      <p className="text-xs text-ink-muted mt-1.5 max-w-sm mx-auto">
                        Generated by <span className="font-mono">analyze_and_export.py</span> in the CacheQoS notebook. Processed strictly in your browser.
                      </p>
                      <div className="mt-5 flex flex-wrap items-center justify-center gap-3">
                        <button
                          type="button"
                          onClick={() => fileInputRef.current?.click()}
                          className="inline-flex items-center gap-2 px-5 py-2.5 text-sm font-medium text-white bg-accent hover:bg-accent-hover rounded-lg transition-colors cursor-pointer"
                        >
                          <Upload className="w-4 h-4" aria-hidden="true" />
                          Choose JSON File
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setShowPaste((prev) => !prev);
                            setError(null);
                          }}
                          className="inline-flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium text-ink-secondary hover:text-ink bg-surface border border-hairline hover:border-hairline-strong rounded-lg transition-colors cursor-pointer"
                        >
                          {showPaste ? 'Hide Paste Box' : 'Paste JSON'}
                        </button>
                      </div>
                    </div>

                    {/* Optional Paste JSON Drawer */}
                    {showPaste && (
                      <div className="space-y-2.5 animate-view-enter">
                        <label
                          htmlFor="gate-paste-json"
                          className="block text-xs font-medium text-ink-secondary"
                        >
                          Paste raw <span className="font-mono">dashboard_data.json</span> payload
                        </label>
                        <textarea
                          id="gate-paste-json"
                          rows={4}
                          value={pastedText}
                          onChange={(e) => {
                            setPastedText(e.target.value);
                            if (error) setError(null);
                          }}
                          placeholder='{"schema_version": "1.0", "runs": [...]}'
                          className="w-full rounded-lg border border-hairline bg-canvas p-3 font-mono text-xs text-ink placeholder:text-ink-muted/70 focus:border-accent"
                        />
                        <div className="flex justify-end">
                          <button
                            type="button"
                            disabled={!pastedText.trim()}
                            onClick={() => processJsonText(pastedText, 'Pasted JSON')}
                            className="px-4 py-2 text-xs font-medium text-white bg-accent hover:bg-accent-hover disabled:opacity-45 disabled:cursor-not-allowed rounded-lg transition-colors cursor-pointer"
                          >
                            Validate Pasted JSON
                          </button>
                        </div>
                      </div>
                    )}

                    {/* Error Alert */}
                    {error && (
                      <div
                        role="alert"
                        className="rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-xs text-red-800 leading-relaxed"
                      >
                        {error}
                      </div>
                    )}

                    {/* Quiet secondary rehearsal option */}
                    <div className="pt-4 border-t border-hairline flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
                      <span className="text-ink-muted">
                        Need a quick rehearsal without a local file?
                      </span>
                      <button
                        type="button"
                        onClick={handlePreviewSample}
                        className="font-medium text-accent hover:text-accent-hover underline underline-offset-4 cursor-pointer text-left sm:text-right"
                      >
                        Use Bundled T4 Sample
                      </button>
                    </div>
                  </div>
                </div>
              ) : (
                /* Stage 2: Verified Audit Summary before Presenter Reveals Results */
                <div className="bg-surface border border-blue-200 rounded-2xl shadow-sm overflow-hidden animate-view-enter">
                  <div className="px-6 py-4 bg-blue-50/60 border-b border-blue-100 flex items-center justify-between gap-4">
                    <div className="flex items-center gap-2.5 min-w-0">
                      <CheckCircle2 className="w-5 h-5 text-pol-load shrink-0" aria-hidden="true" />
                      <div className="min-w-0">
                        <h2 className="font-display text-base font-semibold text-ink">
                          Dataset Validated &amp; Ready
                        </h2>
                        <p className="font-mono text-xs text-ink-secondary truncate">
                          {verified.label}
                        </p>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => setVerified(null)}
                      aria-label="Choose a different JSON file"
                      className="p-1.5 text-ink-muted hover:text-ink rounded-lg hover:bg-surface transition-colors cursor-pointer shrink-0"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  </div>

                  <div className="p-6 space-y-5">
                    {/* Crisp 4-metric pre-flight readout */}
                    <div className="grid grid-cols-2 gap-px bg-hairline border border-hairline rounded-xl overflow-hidden">
                      <div className="bg-canvas p-4">
                        <div className="text-[11px] text-ink-muted">Benchmark Runs</div>
                        <div className="font-mono text-2xl font-semibold text-ink tabular-nums mt-1">
                          {verified.data.summary.num_runs}
                        </div>
                        <div className="font-mono text-[11px] text-ink-secondary mt-0.5">
                          Schema v{verified.data.schema_version}
                        </div>
                      </div>
                      <div className="bg-canvas p-4">
                        <div className="text-[11px] text-ink-muted">Valid Trials</div>
                        <div className="font-mono text-2xl font-semibold text-pol-load tabular-nums mt-1">
                          {verified.data.summary.valid_rows.toLocaleString()}
                        </div>
                        <div className="font-mono text-[11px] text-ink-secondary tabular-nums mt-0.5">
                          {verified.data.summary.rejected_rows} rejected
                        </div>
                      </div>
                      <div className="bg-canvas p-4">
                        <div className="text-[11px] text-ink-muted">Min Block Overlap</div>
                        <div className="font-mono text-2xl font-semibold text-ink tabular-nums mt-1">
                          {minOverlap !== null && Number.isFinite(minOverlap) ? `${minOverlap.toFixed(0)}%` : '—'}
                        </div>
                        <div className="font-mono text-[11px] text-ink-secondary mt-0.5">
                          Seeds: {uniqueSeeds.length > 0 ? uniqueSeeds.join(', ') : '—'}
                        </div>
                      </div>
                      <div className="bg-canvas p-4">
                        <div className="text-[11px] text-ink-muted">Primary Run</div>
                        <div className="font-mono text-sm font-semibold text-ink mt-2 truncate" title={primaryRun?.run_id}>
                          {primaryRun?.run_id ?? '—'}
                        </div>
                        <div className="font-mono text-[11px] text-ink-secondary tabular-nums mt-1">
                          {primaryRun ? `${primaryRun.valid_rows} valid · ${primaryRun.rejected_rows} rejected` : '—'}
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-2 text-xs text-ink-secondary">
                      <Cpu className="w-3.5 h-3.5 text-ink-muted shrink-0" aria-hidden="true" />
                      <span>
                        All {uniqueFamilies.length} experiment families verified. Click below to open the interactive workbench.
                      </span>
                    </div>

                    <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3 pt-1">
                      <button
                        type="button"
                        onClick={() => onConfirmOpen(verified.data, verified.label)}
                        className="flex-1 inline-flex items-center justify-center gap-2 px-5 py-3 text-sm font-semibold text-white bg-accent hover:bg-accent-hover rounded-lg transition-colors cursor-pointer"
                      >
                        Show Benchmark Results
                        <ArrowRight className="w-4 h-4" aria-hidden="true" />
                      </button>
                      <button
                        type="button"
                        onClick={() => setVerified(null)}
                        className="px-4 py-3 text-sm font-medium text-ink-secondary hover:text-ink border border-hairline hover:border-hairline-strong rounded-lg transition-colors cursor-pointer"
                      >
                        Replace File
                      </button>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </main>

      <footer className="border-t border-hairline bg-surface">
        <div className="max-w-[1360px] mx-auto px-4 sm:px-6 lg:px-8 py-4 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 text-xs text-ink-muted">
          <span>CacheQoS · Final-Year CSE Capstone Evaluation Suite</span>
          <span className="font-mono">Client-side parsing · No data leaves your browser</span>
        </div>
      </footer>
    </div>
  );
}
