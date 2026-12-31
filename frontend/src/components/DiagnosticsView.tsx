import { useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertTriangle } from 'lucide-react';
import type { DashboardData } from '../types/cacheqos';
import {
  FAMILY_LABELS,
  computeCarryoverStats,
  formatRunTitle,
  formatShortPrevConfig,
  pickPrimaryRun,
} from '../utils/cacheqos';

interface DiagnosticsViewProps {
  data: DashboardData;
}

export function DiagnosticsView({ data }: DiagnosticsViewProps) {
  const defaultRun = useMemo(() => pickPrimaryRun(data.runs), [data.runs]);
  const [selectedRunId, setSelectedRunId] = useState<string>(defaultRun.run_id);
  const [targetPolicy, setTargetPolicy] = useState<'LOAD_CS' | 'BOTH_CS'>('LOAD_CS');

  const run = data.runs.find((r) => r.run_id === selectedRunId) || defaultRun;
  const isMicroScale = (run.policies.DEFAULT.fg_span_p50_ms ?? 1) < 0.5;
  const factor = isMicroScale ? 1000 : 1;
  const unit = isMicroScale ? 'µs' : 'ms';
  const digits = isMicroScale ? 1 : 3;

  const activeStats = useMemo(
    () => computeCarryoverStats(run, targetPolicy),
    [run, targetPolicy]
  );
  const loadStats = useMemo(() => computeCarryoverStats(run, 'LOAD_CS'), [run]);
  const bothStats = useMemo(() => computeCarryoverStats(run, 'BOTH_CS'), [run]);

  const chartData = useMemo(() => {
    return activeStats.entries.map((entry) => ({
      name: formatShortPrevConfig(entry.prevConfig),
      fullName: entry.prevConfig,
      value: Number((entry.p50Ms * factor).toFixed(digits)),
      n: entry.n,
      deltaPct: entry.deltaFromOverallPct,
    }));
  }, [activeStats, factor, digits]);

  const overallVal = Number(((run.policies[targetPolicy].fg_span_p50_ms ?? 0) * factor).toFixed(digits));
  const minDomain = activeStats.minMs > 0 ? Math.floor(activeStats.minMs * factor * 0.92 * 10) / 10 : 0;
  const maxDomain = activeStats.maxMs > 0 ? Math.ceil(activeStats.maxMs * factor * 1.04 * 10) / 10 : 'auto';

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-hairline pb-5">
        <div>
          <p className="text-xs text-ink-muted mb-1.5">Statistical Rigor &amp; Cache-State Contamination Audit</p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight text-ink">
            Carryover Bias &amp; Trial Validity Diagnostics
          </h1>
          <p className="text-sm text-ink-secondary mt-2 max-w-2xl leading-relaxed">
            Because GPU L2 retains state across consecutive launches, measuring fixed orders introduces hidden bias.
            Seeded randomized permutations expose how sensitive <span className="font-mono text-xs text-ink">LOAD_CS</span> is to its immediately preceding trial compared to <span className="font-mono text-xs text-ink">BOTH_CS</span>.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          <label htmlFor="diag-run-select" className="sr-only">
            Select run for carryover inspection
          </label>
          <select
            id="diag-run-select"
            value={run.run_id}
            onChange={(e) => setSelectedRunId(e.target.value)}
            className="px-3 py-2 text-xs font-medium bg-surface border border-hairline rounded-lg text-ink cursor-pointer"
          >
            {data.runs.map((r) => (
              <option key={r.run_id} value={r.run_id}>
                {formatRunTitle(r)}
              </option>
            ))}
          </select>

          <div className="inline-flex items-center p-0.5 bg-surface-subtle rounded-lg border border-hairline">
            <button
              type="button"
              onClick={() => setTargetPolicy('LOAD_CS')}
              className={`px-3 py-1.5 text-xs font-mono font-medium rounded-md transition-colors cursor-pointer ${
                targetPolicy === 'LOAD_CS' ? 'bg-surface text-ink shadow-xs' : 'text-ink-secondary hover:text-ink'
              }`}
            >
              LOAD_CS
            </button>
            <button
              type="button"
              onClick={() => setTargetPolicy('BOTH_CS')}
              className={`px-3 py-1.5 text-xs font-mono font-medium rounded-md transition-colors cursor-pointer ${
                targetPolicy === 'BOTH_CS' ? 'bg-surface text-ink shadow-xs' : 'text-ink-secondary hover:text-ink'
              }`}
            >
              BOTH_CS
            </button>
          </div>
        </div>
      </div>

      {/* Spread Comparison Strip */}
      <section className="grid grid-cols-1 md:grid-cols-3 border border-hairline rounded-xl bg-surface divide-y md:divide-y-0 md:divide-x divide-hairline overflow-hidden">
        <div className="p-5">
          <div className="text-xs text-ink-muted">LOAD_CS Predecessor Spread</div>
          <div className="font-mono text-2xl font-semibold text-pol-default tabular-nums mt-1.5">
            {(loadStats.spreadMs * factor).toFixed(digits)} <span className="text-xs text-ink-muted font-normal">{unit}</span>
          </div>
          <div className="font-mono text-[11px] text-ink-secondary tabular-nums mt-1">
            {loadStats.spreadPct.toFixed(1)}% of median ({(loadStats.minMs * factor).toFixed(digits)} – {(loadStats.maxMs * factor).toFixed(digits)} {unit})
          </div>
        </div>

        <div className="p-5">
          <div className="text-xs text-ink-muted">BOTH_CS Predecessor Spread</div>
          <div className="font-mono text-2xl font-semibold text-pol-both tabular-nums mt-1.5">
            {(bothStats.spreadMs * factor).toFixed(digits)} <span className="text-xs text-ink-muted font-normal">{unit}</span>
          </div>
          <div className="font-mono text-[11px] text-ink-secondary tabular-nums mt-1">
            {bothStats.spreadPct.toFixed(1)}% of median ({(bothStats.minMs * factor).toFixed(digits)} – {(bothStats.maxMs * factor).toFixed(digits)} {unit})
          </div>
        </div>

        <div className="p-5">
          <div className="text-xs text-ink-muted">Valid Trial Integrity</div>
          <div className="font-mono text-2xl font-semibold text-pol-load tabular-nums mt-1.5">
            {data.summary.valid_rows.toLocaleString()} <span className="text-xs text-ink-muted font-normal">/ {data.summary.total_rows.toLocaleString()}</span>
          </div>
          <div className="font-mono text-[11px] text-ink-secondary tabular-nums mt-1">
            {data.summary.rejected_rows} rejected timestamp intervals across {data.summary.num_runs} runs
          </div>
        </div>
      </section>

      {/* Carryover Bar Chart */}
      <div className="bg-surface border border-hairline rounded-xl p-5">
        <div className="flex flex-wrap items-baseline justify-between gap-2 mb-4">
          <div>
            <h2 className="text-sm font-semibold text-ink">
              {targetPolicy} P50 Latency Conditioned on Previous Trial ({run.run_id})
            </h2>
            <p className="text-xs text-ink-muted mt-0.5">
              Dashed reference line shows overall {targetPolicy} P50 ({overallVal} {unit}). Tighter clustering indicates better L2 stability.
            </p>
          </div>
          <span className="font-mono text-[11px] text-ink-muted tabular-nums">
            {activeStats.entries.length} predecessor states
          </span>
        </div>

        <div className="h-[320px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} layout="vertical" margin={{ top: 6, right: 24, left: 10, bottom: 6 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
              <XAxis
                type="number"
                domain={[minDomain, maxDomain]}
                tick={{ fontSize: 11, fill: '#64748b', fontFamily: 'IBM Plex Mono' }}
                axisLine={{ stroke: '#cbd5e1' }}
                tickLine={false}
                unit={` ${unit}`}
              />
              <YAxis
                type="category"
                dataKey="name"
                tick={{ fontSize: 11, fill: '#334155', fontFamily: 'IBM Plex Mono' }}
                axisLine={false}
                tickLine={false}
                width={160}
              />
              <Tooltip
                cursor={{ fill: '#f1f5f9' }}
                contentStyle={{
                  backgroundColor: '#ffffff',
                  border: '1px solid #cbd5e1',
                  borderRadius: '8px',
                  fontSize: '12px',
                  fontFamily: 'IBM Plex Mono',
                }}
                formatter={(value, _name, item) => [
                  `${Number(value).toFixed(digits)} ${unit} (n=${item.payload.n})`,
                  `After ${item.payload.fullName}`,
                ]}
              />
              <ReferenceLine x={overallVal} stroke="#0f172a" strokeDasharray="4 4" strokeWidth={1.5} />
              <Bar dataKey="value" radius={[0, 4, 4, 0]} maxBarSize={22}>
                {chartData.map((entry, idx) => (
                  <Cell
                    key={idx}
                    fill={
                      entry.value > overallVal * 1.01
                        ? '#d95f02'
                        : targetPolicy === 'BOTH_CS'
                        ? '#1d4ed8'
                        : '#0f766e'
                    }
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Run Validity & Overlap Audit Table */}
      <div className="bg-surface border border-hairline rounded-xl overflow-hidden">
        <div className="px-5 py-3.5 border-b border-hairline flex items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-ink">Run Health, Overlap &amp; SM Isolation Audit</h3>
          <span className="text-xs text-ink-muted">100% block overlap + 0% shared SMs isolates L2 contention</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-hairline bg-canvas text-[11px] font-medium text-ink-muted">
                <th className="py-2.5 px-4">Run ID</th>
                <th className="py-2.5 px-3">Family</th>
                <th className="py-2.5 px-3 text-right">Seed</th>
                <th className="py-2.5 px-3 text-right">Valid / Total</th>
                <th className="py-2.5 px-3 text-right">Rejected</th>
                <th className="py-2.5 px-3 text-right">Overlap Min</th>
                <th className="py-2.5 px-3 text-right">Partial %</th>
                <th className="py-2.5 px-4 text-right">Shared SM %</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-hairline font-mono text-xs tabular-nums">
              {data.runs.map((r) => {
                const p = r.policies.BOTH_CS;
                return (
                  <tr key={r.run_id} className="hover:bg-surface-subtle/50 transition-colors">
                    <td className="py-2.5 px-4 font-medium text-ink">{r.run_id}</td>
                    <td className="py-2.5 px-3 font-sans text-ink-secondary">{FAMILY_LABELS[r.family] || r.family}</td>
                    <td className="py-2.5 px-3 text-right text-ink-secondary">{r.metadata.seed ?? '—'}</td>
                    <td className="py-2.5 px-3 text-right text-ink">{r.valid_rows} / {r.total_rows}</td>
                    <td className="py-2.5 px-3 text-right text-pol-load">{r.rejected_rows}</td>
                    <td className="py-2.5 px-3 text-right text-ink-secondary">{p.overlap_min_pct?.toFixed(1) ?? '—'}%</td>
                    <td className="py-2.5 px-3 text-right text-ink-secondary">{p.partial_overlap_trial_pct?.toFixed(1) ?? '—'}%</td>
                    <td className="py-2.5 px-4 text-right text-ink-secondary">{p.shared_sm_trial_pct?.toFixed(1) ?? '—'}%</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Explicit Caveats for Examiner Transparency */}
      <section className="bg-surface border border-hairline rounded-xl p-5">
        <div className="flex items-center gap-2 mb-3">
          <AlertTriangle className="w-4 h-4 text-pol-default shrink-0" aria-hidden="true" />
          <h3 className="text-sm font-semibold text-ink">Methodological Caveats &amp; Measurement Scope</h3>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-5 text-xs text-ink-secondary leading-relaxed">
          <div>
            <div className="font-medium text-ink mb-1">Hints, Not Hard Partitions</div>
            PTX <span className="font-mono">.cs</span>, <span className="font-mono">.ca</span>, and <span className="font-mono">.wb</span> modifiers are architectural eviction/allocation hints rather than guaranteed hardware L2 way-partitioning.
          </div>
          <div>
            <div className="font-medium text-ink mb-1">Logical vs Hardware DRAM BW</div>
            Reported <span className="font-mono">bg_eff_gbps</span> reflects logical read + bulk-write bytes divided by BG CUDA event time (small checksum stores excluded), not Nsight hardware DRAM counter traffic.
          </div>
          <div>
            <div className="font-medium text-ink mb-1">Single-Architecture Scope</div>
            All measurements were collected on NVIDIA Tesla T4 (<span className="font-mono">sm_75</span>, 40 SMs, 4 MiB L2, CUDA 13.0). Carryover and eviction thresholds may shift on Ampere/Hopper L2 hierarchies.
          </div>
        </div>
      </section>
    </div>
  );
}
