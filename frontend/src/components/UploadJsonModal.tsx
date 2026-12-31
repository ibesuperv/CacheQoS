import { useRef, useState, type ChangeEvent, type DragEvent } from 'react';
import { FileJson, RotateCcw, Upload, X } from 'lucide-react';
import type { DashboardData } from '../types/cacheqos';
import { parseDashboardData } from '../utils/cacheqos';

interface UploadJsonModalProps {
  open: boolean;
  onClose: () => void;
  onLoadData: (data: DashboardData, label: string) => void;
  onResetDefault: () => void;
  onClearToGate?: () => void;
  isCustomLoaded: boolean;
}

export function UploadJsonModal({
  open,
  onClose,
  onLoadData,
  onResetDefault,
  onClearToGate,
  isCustomLoaded,
}: UploadJsonModalProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [pastedText, setPastedText] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);

  if (!open) return null;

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
    onLoadData(result.data, sourceLabel);
    setPastedText('');
    setError(null);
    onClose();
  };

  const handleFile = async (file: File | undefined) => {
    if (!file) return;
    const text = await file.text();
    processJsonText(text, file.name);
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

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 backdrop-blur-[1px] p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="upload-json-title"
    >
      <div className="bg-surface border border-hairline rounded-xl w-full max-w-lg shadow-xl overflow-hidden">
        <div className="px-5 py-4 border-b border-hairline flex items-center justify-between gap-4">
          <div>
            <h2 id="upload-json-title" className="font-display text-base font-semibold text-ink">
              Load Colab dashboard_data.json
            </h2>
            <p className="text-xs text-ink-muted mt-0.5">
              Upload any <span className="font-mono">analyze_and_export.py</span> output to update all charts live
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close upload dialog"
            className="p-1.5 text-ink-muted hover:text-ink rounded-lg hover:bg-surface-subtle transition-colors cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 space-y-4">
          {/* Drop zone */}
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
            className={`border border-dashed rounded-xl p-6 text-center transition-colors ${
              dragging
                ? 'border-accent bg-blue-50/50'
                : 'border-hairline-strong bg-canvas hover:bg-surface-subtle/60'
            }`}
          >
            <FileJson className="w-7 h-7 text-accent mx-auto mb-2" aria-hidden="true" />
            <p className="text-sm font-medium text-ink">Drop dashboard_data.json here</p>
            <p className="text-xs text-ink-muted mt-1">
              Supports FAST_DEMO (6 runs) or FULL_CONFIRM (22 runs)
            </p>
            <input
              ref={fileInputRef}
              type="file"
              accept="application/json,.json"
              onChange={handleFileChange}
              className="hidden"
              aria-label="Choose dashboard JSON file"
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="mt-3 inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium text-ink bg-surface border border-hairline hover:border-hairline-strong rounded-lg transition-colors cursor-pointer"
            >
              <Upload className="w-3.5 h-3.5" aria-hidden="true" />
              Choose File
            </button>
          </div>

          {/* Paste JSON fallback */}
          <div>
            <label htmlFor="paste-json-input" className="block text-xs font-medium text-ink-secondary mb-1.5">
              Or paste raw JSON content
            </label>
            <textarea
              id="paste-json-input"
              rows={4}
              value={pastedText}
              onChange={(e) => {
                setPastedText(e.target.value);
                if (error) setError(null);
              }}
              placeholder='{"schema_version": "1.0", "runs": [...]}'
              className="w-full rounded-lg border border-hairline bg-canvas p-3 font-mono text-xs text-ink placeholder:text-ink-muted/70 focus:border-accent"
            />
          </div>

          {error && (
            <div
              role="alert"
              className="rounded-lg bg-red-50 border border-red-200 px-3.5 py-2.5 text-xs text-red-800"
            >
              {error}
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-hairline">
            <div className="flex flex-wrap items-center gap-2">
              {onClearToGate && (
                <button
                  type="button"
                  onClick={() => {
                    onClearToGate();
                    setError(null);
                    onClose();
                  }}
                  className="inline-flex items-center gap-1.5 px-2.5 py-2 text-xs font-medium text-ink-secondary hover:text-ink transition-colors cursor-pointer"
                >
                  <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
                  Return to Upload Screen
                </button>
              )}
              {isCustomLoaded && (
                <button
                  type="button"
                  onClick={() => {
                    onResetDefault();
                    setError(null);
                    onClose();
                  }}
                  className="inline-flex items-center gap-1.5 px-2.5 py-2 text-xs font-medium text-ink-secondary hover:text-ink transition-colors cursor-pointer"
                >
                  Use Bundled T4 Sample
                </button>
              )}
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={onClose}
                className="px-4 py-2 text-xs font-medium text-ink-secondary hover:text-ink rounded-lg transition-colors cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={!pastedText.trim()}
                onClick={() => processJsonText(pastedText, 'Pasted JSON')}
                className="px-4 py-2 text-xs font-medium text-white bg-accent hover:bg-accent-hover disabled:opacity-45 disabled:cursor-not-allowed rounded-lg transition-colors cursor-pointer"
              >
                Load Pasted JSON
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
