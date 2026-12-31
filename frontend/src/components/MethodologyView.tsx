import { useState } from 'react';
import { Check, Copy, ChevronDown, ChevronUp } from 'lucide-react';
import type { DashboardData } from '../types/cacheqos';
import { ISA_LOWERING_TABLE, SOURCE_AUDIT_REGISTRY } from '../data/methodologyData';
import { buildVivaBriefText } from '../utils/cacheqos';

interface MethodologyViewProps {
  data: DashboardData;
}

const PIPELINE_STAGES = [
  {
    step: '01',
    title: 'Source Integrity',
    detail: '4 standalone .cu kernels materialized and asserted against exact SHA-256 digests before compilation.',
  },
  {
    step: '02',
    title: 'ISA Audit (sm_75)',
    detail: 'Compiled with nvcc -O2 -arch=sm_75; cuobjdump asserts LDG.E.EF.SYS and STG.E.EF.SYS appear in lowered SASS.',
  },
  {
    step: '03',
    title: 'Sentinel Validation',
    detail: 'Per-configuration host vs GPU verification outside timing, including 0xDEADBEEF / -9999.5f unwritten guards.',
  },
  {
    step: '04',
    title: 'Randomized Trials',
    detail: 'Seeded Fisher-Yates mode shuffling per round with per-block %globaltimer and %smid overlap verification.',
  },
];

export function MethodologyView({ data }: MethodologyViewProps) {
  const [expandedFile, setExpandedFile] = useState<string | null>(SOURCE_AUDIT_REGISTRY[0].file);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  const sampleMeta = data.runs[0]?.metadata;

  const handleCopy = async (key: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      window.setTimeout(() => setCopiedKey(null), 1800);
    } catch {
      setCopiedKey(null);
    }
  };

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-hairline pb-5">
        <div>
          <p className="text-xs text-ink-muted mb-1.5">Reproducibility, CUDA Compilation &amp; Turing SASS Verification</p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight text-ink">
            Experimental Pipeline &amp; ISA Audit
          </h1>
          <p className="text-sm text-ink-secondary mt-2 max-w-2xl leading-relaxed">
            Every benchmark run is traceable from verified SHA-256 CUDA sources through lowered <span className="font-mono text-xs text-ink">sm_75</span> machine instructions to normalized JSON metrics exported directly from Google Colab.
          </p>
        </div>

        <button
          type="button"
          onClick={() => handleCopy('brief', buildVivaBriefText(data))}
          className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium text-ink bg-surface border border-hairline hover:border-hairline-strong rounded-lg transition-colors whitespace-nowrap shrink-0 cursor-pointer"
        >
          {copiedKey === 'brief' ? (
            <>
              <Check className="w-3.5 h-3.5 text-pol-load" aria-hidden="true" />
              Copied Summary
            </>
          ) : (
            <>
              <Copy className="w-3.5 h-3.5 text-ink-muted" aria-hidden="true" />
              Copy Viva Brief
            </>
          )}
        </button>
      </div>

      {/* 4-Stage Pipeline */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 border border-hairline rounded-xl bg-surface divide-y sm:divide-y-0 sm:divide-x divide-hairline overflow-hidden">
        {PIPELINE_STAGES.map((stage) => (
          <div key={stage.step} className="p-5">
            <div className="font-mono text-xs text-pol-both font-medium">{stage.step}.</div>
            <h2 className="text-sm font-semibold text-ink mt-1">{stage.title}</h2>
            <p className="text-xs text-ink-secondary leading-relaxed mt-2">{stage.detail}</p>
          </div>
        ))}
      </section>

      {/* PTX to Turing SASS Table */}
      <div className="bg-surface border border-hairline rounded-xl overflow-hidden">
        <div className="px-5 py-3.5 border-b border-hairline flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-ink">PTX to Turing SASS Lowering Audit (sm_75)</h2>
          <span className="font-mono text-[11px] text-ink-muted">
            {sampleMeta?.nvcc_version || 'nvcc release 13.0, V13.0.88'}
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-hairline bg-canvas text-[11px] font-medium text-ink-muted">
                <th className="py-2.5 px-4">Stream Role</th>
                <th className="py-2.5 px-3">PTX Instruction</th>
                <th className="py-2.5 px-3">Lowered Turing SASS</th>
                <th className="py-2.5 px-3">Cache Scope</th>
                <th className="py-2.5 px-4">Expected L2 Behavior</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-hairline text-xs">
              {ISA_LOWERING_TABLE.map((row) => (
                <tr key={row.ptx} className="hover:bg-surface-subtle/50 transition-colors">
                  <td className="py-2.5 px-4 font-medium text-ink">{row.role}</td>
                  <td className="py-2.5 px-3 font-mono text-ink-secondary">{row.ptx}</td>
                  <td className="py-2.5 px-3 font-mono font-medium text-pol-both">{row.sass}</td>
                  <td className="py-2.5 px-3 font-mono text-ink-muted">{row.scope}</td>
                  <td className="py-2.5 px-4 text-ink-secondary">{row.behavior}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* SHA-256 Source Registry */}
      <section className="space-y-3">
        <div className="flex items-baseline justify-between gap-2">
          <h2 className="text-sm font-semibold text-ink">Verified CUDA Source Registry</h2>
          <span className="text-xs text-ink-muted">Click any file to inspect key kernel excerpt &amp; checksum</span>
        </div>

        <div className="border border-hairline rounded-xl bg-surface divide-y divide-hairline overflow-hidden">
          {SOURCE_AUDIT_REGISTRY.map((entry) => {
            const open = expandedFile === entry.file;
            const matchedRun = data.runs.find((r) => r.metadata.source_sha256 === entry.sha256);
            return (
              <div key={entry.file}>
                <button
                  type="button"
                  onClick={() => setExpandedFile(open ? null : entry.file)}
                  aria-expanded={open}
                  className="w-full px-5 py-4 flex items-center justify-between gap-4 text-left hover:bg-surface-subtle/50 transition-colors cursor-pointer"
                >
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-ink">{entry.file}</span>
                      {matchedRun && (
                        <span className="text-[11px] font-mono text-pol-load">
                          · matched in dataset
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-ink-secondary mt-1">{entry.purpose}</p>
                  </div>
                  {open ? (
                    <ChevronUp className="w-4 h-4 text-ink-muted shrink-0" aria-hidden="true" />
                  ) : (
                    <ChevronDown className="w-4 h-4 text-ink-muted shrink-0" aria-hidden="true" />
                  )}
                </button>

                {open && (
                  <div className="px-5 pb-5 pt-1 bg-canvas/60 border-t border-hairline space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono">
                      <span className="text-ink-muted break-all">
                        SHA-256: <span className="text-ink">{entry.sha256}</span>
                      </span>
                      <button
                        type="button"
                        onClick={() => handleCopy(entry.file, entry.sha256)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 bg-surface border border-hairline rounded-md text-ink hover:border-hairline-strong transition-colors cursor-pointer whitespace-nowrap shrink-0"
                      >
                        {copiedKey === entry.file ? 'Copied' : 'Copy Hash'}
                      </button>
                    </div>
                    <pre className="p-4 rounded-lg bg-[#0f172a] text-[#e2e8f0] font-mono text-xs leading-relaxed overflow-x-auto">
                      <code>{entry.highlightCode}</code>
                    </pre>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>

      {/* Dataset Metadata Snapshot */}
      <section className="bg-surface border border-hairline rounded-xl p-5">
        <h3 className="text-sm font-semibold text-ink mb-3">Active Dataset Provenance</h3>
        <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
          <div>
            <dt className="text-ink-muted">Schema Version</dt>
            <dd className="font-mono text-ink mt-0.5">{data.schema_version}</dd>
          </div>
          <div>
            <dt className="text-ink-muted">Generated At (UTC)</dt>
            <dd className="font-mono text-ink mt-0.5 tabular-nums">{data.generated_at.replace('T', ' ').slice(0, 19)}</dd>
          </div>
          <div>
            <dt className="text-ink-muted">Hardware Target</dt>
            <dd className="font-mono text-ink mt-0.5">
              {sampleMeta?.gpu_name || 'Tesla T4'} (sm_{(sampleMeta?.compute_capability || '7.5').replace('.', '')})
            </dd>
          </div>
          <div>
            <dt className="text-ink-muted">CUDA Driver / Runtime</dt>
            <dd className="font-mono text-ink mt-0.5 tabular-nums">
              {sampleMeta?.cuda_driver_version ? (sampleMeta.cuda_driver_version / 1000).toFixed(1) : '13.0'} /{' '}
              {sampleMeta?.cuda_runtime_version ? (sampleMeta.cuda_runtime_version / 1000).toFixed(1) : '13.0'}
            </dd>
          </div>
        </dl>
      </section>
    </div>
  );
}
