import { useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ArrowRight, Download, Play } from 'lucide-react';
import type { AppTab, BenchmarkRun, DashboardData, PolicyKey } from '../types/cacheqos';
import {
  POLICY_KEYS,
  SERIES_META,
  computeBgThroughputDeltaPct,
  formatMs,
  formatRegimeLabel,
  formatRunTitle,
  formatSignedPct,
} from '../utils/cacheqos';
import { L2CacheDiagram } from './L2CacheDiagram';

interface OverviewViewProps {
  data: DashboardData;
  selectedRunId: string;
  onSelectRun: (runId: string) => void;
  onNavigateTab: (tab: AppTab) => void;
  onExportCsv: () => void;
  dataSourceLabel: string;
}

export function OverviewView({
  data,
  selectedRunId,
  onSelectRun,
  onNavigateTab,
  onExportCsv,
  dataSourceLabel,
}: OverviewViewProps) {
  const [timingSource, setTimingSource] = useState<'span' | 'event'>('span');
  const [diagramPolicy, setDiagramPolicy] = useState<PolicyKey>('BOTH_CS');

  const run: BenchmarkRun =
    data.runs.find((r) => r.run_id === selectedRunId) || data.runs[0];

  const isMicroScale = (run.policies.DEFAULT.fg_span_p50_ms ?? 1) < 0.5;
  const scaleFactor = isMicroScale ? 1000 : 1;
  const unitLabel = isMicroScale ? 'µs' : 'ms';
  const digits = isMicroScale ? 1 : 3;

  const latencyChartData = useMemo(() => {
    const rows = [
      {
        name: 'FG Solo',
        key: 'FG_SOLO',
        p50: Number(
          (((timingSource === 'span' ? run.fg_solo.fg_span_p50_ms : run.fg_solo.fg_event_p50_ms) ?? 0) * scaleFactor).toFixed(digits)
        ),
        p95: Number(
          (((timingSource === 'span' ? run.fg_solo.fg_span_p95_ms : run.fg_solo.fg_event_p95_ms) ?? 0) * scaleFactor).toFixed(digits)
        ),
        p99: timingSource === 'span' && run.fg_solo.fg_span_p99_ms !== null
          ? Number((run.fg_solo.fg_span_p99_ms * scaleFactor).toFixed(digits))
          : null,
        pairedRed: null as number | null,
        winPct: null as number | null,
      },
      ...POLICY_KEYS.map((pol) => {
        const p = run.policies[pol];
        return {
          name: SERIES_META[pol].shortLabel,
          key: pol,
          p50: Number(
            (((timingSource === 'span' ? p.fg_span_p50_ms : p.fg_event_p50_ms) ?? 0) * scaleFactor).toFixed(digits)
          ),
          p95: Number(
            (((timingSource === 'span' ? p.fg_span_p95_ms : p.fg_event_p95_ms) ?? 0) * scaleFactor).toFixed(digits)
          ),
          p99: timingSource === 'span' && p.fg_span_p99_ms !== null
            ? Number((p.fg_span_p99_ms * scaleFactor).toFixed(digits))
            : null,
          pairedRed: p.paired_reduction_p50_pct,
          winPct: p.paired_win_pct,
        };
      }),
    ];
    return rows;
  }, [run, timingSource, scaleFactor, digits]);

  const bgChartData = useMemo(() => {
    return POLICY_KEYS.map((pol) => {
      const p = run.policies[pol];
      return {
        name: SERIES_META[pol].shortLabel,
        key: pol,
        concurrent: p.bg_eff_gbps ?? 0,
        solo: p.bg_eff_gbps_solo ?? 0,
        deltaPct: computeBgThroughputDeltaPct(run, pol) ?? 0,
      };
    });
  }, [run]);

  const soloRefVal = Number(
    (((timingSource === 'span' ? run.fg_solo.fg_span_p50_ms : run.fg_solo.fg_event_p50_ms) ?? 0) * scaleFactor).toFixed(digits)
  );

  const latencyMax = useMemo(() => {
    const m = Math.max(
      ...latencyChartData.map((d) => d.p50),
      soloRefVal
    );
    if (isMicroScale) return Math.ceil((m * 1.15) / 20) * 20;
    return Math.ceil(m * 1.16);
  }, [latencyChartData, soloRefVal, isMicroScale]);

  const bgDomain = useMemo<[number, number]>(() => {
    const vals = bgChartData.flatMap((d) => [d.concurrent, d.solo]).filter((v) => v > 0);
    if (vals.length === 0) return [0, 100];
    const min = Math.floor((Math.min(...vals) - 4) / 5) * 5;
    const max = Math.ceil((Math.max(...vals) + 2) / 5) * 5;
    return [Math.max(0, min), max];
  }, [bgChartData]);

  const sortedRuns = useMemo(() => {
    const orderRank: Record<string, number> = {
      synthetic_main: 0,
      write_pressure: 1,
      embedding_headstart: 2,
      embedding_bag: 3,
      synthetic_fgsweep: 4,
      synthetic_reuse: 5,
      other: 6,
    };
    return [...data.runs].sort((a, b) => {
      const ra = orderRank[a.family] ?? 9;
      const rb = orderRank[b.family] ?? 9;
      if (ra !== rb) return ra - rb;
      if (a.family === 'write_pressure') {
        return (a.metadata.write_percent ?? 0) - (b.metadata.write_percent ?? 0);
      }
      if (a.family === 'embedding_headstart') {
        return (a.metadata.requested_fg_delay_us ?? 0) - (b.metadata.requested_fg_delay_us ?? 0);
      }
      return a.run_id.localeCompare(b.run_id);
    });
  }, [data.runs]);

  const both = run.policies.BOTH_CS;
  const def = run.policies.DEFAULT;
  const bothBgDelta = computeBgThroughputDeltaPct(run, 'BOTH_CS');

  const gpuName = run.metadata.gpu_name || 'Tesla T4';
  const cc = run.metadata.compute_capability || '7.5';
  const smCount = run.metadata.sm_count ?? 40;
  const l2MiB = run.metadata.l2_cache_bytes
    ? (run.metadata.l2_cache_bytes / (1024 * 1024)).toFixed(0)
    : '4';

  return (
    <div className="space-y-8">
      {/* Hero Split: Left Research Brief + Right Interactive L2 Model */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
        <div className="lg:col-span-6 flex flex-col justify-center py-2">
          <p className="text-xs font-medium text-ink-muted tracking-normal mb-3">
            {gpuName} · sm_{cc.replace('.', '')} · {smCount} SMs · {l2MiB} MiB L2 · {dataSourceLabel}
          </p>
          <h1 className="font-display text-3xl sm:text-4xl lg:text-[2.6rem] font-bold tracking-tight text-ink leading-[1.12] max-w-xl">
            Software Cache Hints for GPU L2 Isolation
          </h1>
          <p className="text-[15px] text-ink-secondary leading-relaxed max-w-xl mt-4">
            Empirical evaluation of PTX evict-first instructions (<span className="font-mono text-[13px] text-ink">LDG.E.EF.SYS</span> and{' '}
            <span className="font-mono text-[13px] text-ink">STG.E.EF.SYS</span>) on a multi-stream Tesla T4.
            Combining load and store hints unlocks super-additive latency protection for foreground kernels while keeping background throughput intact.
          </p>

          <div className="flex flex-wrap items-center gap-3 mt-6">
            <button
              type="button"
              onClick={() => onNavigateTab('write-pressure')}
              className="inline-flex items-center gap-1.5 px-5 py-2.5 text-sm font-medium text-white bg-accent hover:bg-accent-hover rounded-lg transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              Explore Write Pressure
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-x-5 gap-y-2 mt-7 pt-5 border-t border-hairline text-xs text-ink-muted font-mono tabular-nums">
            <span>{data.summary.num_runs} runs loaded</span>
            <span aria-hidden="true">·</span>
            <span>{data.summary.valid_rows.toLocaleString()} valid trials</span>
            <span aria-hidden="true">·</span>
            <span>{data.summary.rejected_rows} rejected</span>
            <span aria-hidden="true">·</span>
            <span>SASS audited</span>
          </div>
        </div>

        <div className="lg:col-span-6">
          <L2CacheDiagram
            run={run}
            activePolicy={diagramPolicy}
            onSelectPolicy={setDiagramPolicy}
          />
        </div>
      </section>

      {/* Full-width 4-Column KPI Strip */}
      <section
        aria-label="Key measured findings for selected run"
        className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 border border-hairline rounded-xl bg-surface divide-y sm:divide-y-0 sm:divide-x divide-hairline overflow-hidden"
      >
        <div className="p-5">
          <div className="text-xs text-ink-muted">BOTH_CS Latency Reduction</div>
          <div className="mt-1.5 flex items-baseline gap-1.5">
            <span className="font-mono text-2xl sm:text-[1.7rem] font-semibold text-pol-both tabular-nums">
              {both.paired_reduction_p50_pct !== null
                ? `-${both.paired_reduction_p50_pct.toFixed(1)}`
                : 'N/A'}
            </span>
            <span className="font-mono text-xs text-ink-muted">%</span>
          </div>
          <div className="font-mono text-[11px] text-ink-secondary tabular-nums mt-1.5">
            {((def.fg_span_p50_ms ?? 0) * scaleFactor).toFixed(digits)} → {((both.fg_span_p50_ms ?? 0) * scaleFactor).toFixed(digits)} {unitLabel} · {both.paired_win_pct?.toFixed(0) ?? '0'}% win
          </div>
        </div>

        <div className="p-5">
          <div className="text-xs text-ink-muted">2×2 Interaction (Δint)</div>
          <div className="mt-1.5 flex items-baseline gap-1.5">
            <span className="font-mono text-2xl sm:text-[1.7rem] font-semibold text-ink tabular-nums">
              {run.interaction.delta_int_p50_us !== null
                ? `${run.interaction.delta_int_p50_us > 0 ? '+' : ''}${run.interaction.delta_int_p50_us.toFixed(Math.abs(run.interaction.delta_int_p50_us) < 20 ? 2 : 0)}`
                : 'N/A'}
            </span>
            <span className="font-mono text-xs text-ink-muted">µs</span>
          </div>
          <div className="font-mono text-[11px] text-ink-secondary tabular-nums mt-1.5">
            {formatSignedPct(run.interaction.delta_int_pct_of_default, 1)} of DEFAULT · {formatRegimeLabel(run.interaction.regime)}
          </div>
        </div>

        <div className="p-5">
          <div className="text-xs text-ink-muted">BG Logical Throughput</div>
          <div className="mt-1.5 flex items-baseline gap-1.5">
            <span className="font-mono text-2xl sm:text-[1.7rem] font-semibold text-pol-load tabular-nums">
              {bothBgDelta !== null ? formatSignedPct(bothBgDelta, 1) : 'N/A'}
            </span>
          </div>
          <div className="font-mono text-[11px] text-ink-secondary tabular-nums mt-1.5">
            {def.bg_eff_gbps?.toFixed(1) ?? 'N/A'} → {both.bg_eff_gbps?.toFixed(1) ?? 'N/A'} GB/s logical R+W
          </div>
        </div>

        <div className="p-5">
          <div className="text-xs text-ink-muted">Overlap / Shared SMs</div>
          <div className="mt-1.5 flex items-baseline gap-1.5">
            <span className="font-mono text-2xl sm:text-[1.7rem] font-semibold text-ink tabular-nums">
              {both.overlap_p50_pct?.toFixed(0) ?? '—'}% / {both.shared_sm_trial_pct?.toFixed(0) ?? '—'}%
            </span>
          </div>
          <div className="font-mono text-[11px] text-ink-secondary tabular-nums mt-1.5">
            Pure L2 contention · {run.rejected_rows} rejected rows
          </div>
        </div>
      </section>

      {/* Run Toolbar */}
      <section className="space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-xl font-bold text-ink">Per-Run Benchmark Explorer</h2>
            <p className="text-xs text-ink-muted mt-0.5">
              Compare P50/P95 latency and concurrent background throughput across cache hint combinations.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <label htmlFor="overview-run-select" className="sr-only">
              Select benchmark run
            </label>
            <select
              id="overview-run-select"
              value={run.run_id}
              onChange={(e) => onSelectRun(e.target.value)}
              className="px-3 py-2 text-xs font-medium bg-surface border border-hairline rounded-lg text-ink cursor-pointer focus:border-accent"
            >
              {sortedRuns.map((r) => (
                <option key={r.run_id} value={r.run_id}>
                  {formatRunTitle(r)}
                </option>
              ))}
            </select>

            <div className="inline-flex items-center p-0.5 bg-surface-subtle rounded-lg border border-hairline">
              <button
                type="button"
                onClick={() => setTimingSource('span')}
                className={`px-2.5 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                  timingSource === 'span'
                    ? 'bg-surface text-ink shadow-xs'
                    : 'text-ink-secondary hover:text-ink'
                }`}
              >
                GPU Block Span
              </button>
              <button
                type="button"
                onClick={() => setTimingSource('event')}
                className={`px-2.5 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                  timingSource === 'event'
                    ? 'bg-surface text-ink shadow-xs'
                    : 'text-ink-secondary hover:text-ink'
                }`}
              >
                CUDA Event
              </button>
            </div>

            <button
              type="button"
              onClick={onExportCsv}
              className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-ink bg-surface border border-hairline hover:border-hairline-strong rounded-lg transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Download className="w-3.5 h-3.5 text-ink-muted" aria-hidden="true" />
              Export CSV
            </button>
          </div>
        </div>

        {/* Two side-by-side scientific charts */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-7 bg-surface border border-hairline rounded-xl p-5">
            <div className="flex items-baseline justify-between gap-2 mb-4">
              <div>
                <h3 className="text-sm font-semibold text-ink">
                  Foreground Latency: P50 ({unitLabel})
                </h3>
                <p className="text-xs text-ink-muted mt-0.5">
                  Lower is better · dashed line marks FG Solo P50 ({soloRefVal} {unitLabel})
                </p>
              </div>
              <span className="font-mono text-[11px] text-ink-muted tabular-nums">
                n = {both.n} / policy
              </span>
            </div>

            <div className="h-[290px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={latencyChartData} margin={{ top: 10, right: 12, left: 4, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis
                    dataKey="name"
                    tick={{ fontSize: 11.5, fill: '#475569' }}
                    axisLine={{ stroke: '#cbd5e1' }}
                    tickLine={false}
                  />
                  <YAxis
                    domain={[0, latencyMax]}
                    tick={{ fontSize: 11, fill: '#64748b', fontFamily: 'IBM Plex Mono' }}
                    axisLine={false}
                    tickLine={false}
                    tickFormatter={(v) => `${v}`}
                    unit={` ${unitLabel}`}
                    width={64}
                  />
                  <Tooltip
                    cursor={{ fill: '#f1f5f9' }}
                    contentStyle={{
                      backgroundColor: '#ffffff',
                      border: '1px solid #cbd5e1',
                      borderRadius: '8px',
                      fontSize: '12px',
                      fontFamily: 'IBM Plex Mono',
                      color: '#0f172a',
                    }}
                    formatter={(val) => [
                      `${Number(val).toFixed(digits)} ${unitLabel}`,
                      'P50 Median',
                    ]}
                  />
                  <Legend
                    wrapperStyle={{ fontSize: '11.5px', paddingTop: '8px' }}
                    formatter={() => 'P50 (median)'}
                  />
                  <ReferenceLine
                    y={soloRefVal}
                    stroke="#475569"
                    strokeDasharray="4 4"
                    strokeWidth={1.5}
                  />
                  <Bar dataKey="p50" name="p50" fill="#1d4ed8" radius={[4, 4, 0, 0]} maxBarSize={42} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="lg:col-span-5 bg-surface border border-hairline rounded-xl p-5">
            <div className="flex items-baseline justify-between gap-2 mb-4">
              <div>
                <h3 className="text-sm font-semibold text-ink">
                  Background Logical Throughput (GB/s)
                </h3>
                <p className="text-xs text-ink-muted mt-0.5">
                  Concurrent vs solo effective logical read + bulk-write
                </p>
              </div>
              <span className="font-mono text-[11px] text-ink-muted">Higher is better</span>
            </div>

            <div className="h-[290px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={bgChartData} margin={{ top: 10, right: 10, left: 4, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis
                    dataKey="name"
                    tick={{ fontSize: 11.5, fill: '#475569' }}
                    axisLine={{ stroke: '#cbd5e1' }}
                    tickLine={false}
                  />
                  <YAxis
                    domain={bgDomain}
                    tick={{ fontSize: 11, fill: '#64748b', fontFamily: 'IBM Plex Mono' }}
                    axisLine={false}
                    tickLine={false}
                    tickFormatter={(v) => String(Math.round(Number(v)))}
                    width={42}
                  />
                  <Tooltip
                    cursor={{ fill: '#f1f5f9' }}
                    contentStyle={{
                      backgroundColor: '#ffffff',
                      border: '1px solid #cbd5e1',
                      borderRadius: '8px',
                      fontSize: '12px',
                      fontFamily: 'IBM Plex Mono',
                      color: '#0f172a',
                    }}
                    formatter={(val, name) => [
                      `${Number(val).toFixed(2)} GB/s`,
                      name === 'concurrent' ? 'Concurrent (FG+BG)' : 'BG Solo',
                    ]}
                  />
                  <Legend
                    wrapperStyle={{ fontSize: '11.5px', paddingTop: '8px' }}
                    formatter={(value) => (value === 'concurrent' ? 'Concurrent' : 'BG Solo')}
                  />
                  <Bar dataKey="concurrent" name="concurrent" fill="#1d4ed8" radius={[4, 4, 0, 0]} maxBarSize={28}>
                    {bgChartData.map((entry) => (
                      <Cell key={entry.key} fill={SERIES_META[entry.key as PolicyKey].color} />
                    ))}
                  </Bar>
                  <Bar dataKey="solo" name="solo" fill="#cbd5e1" radius={[4, 4, 0, 0]} maxBarSize={28} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        {/* Paired Comparison Table */}
        <div className="bg-surface border border-hairline rounded-xl overflow-hidden">
          <div className="px-5 py-3.5 border-b border-hairline flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-ink">Paired Trial Summary Matrix</h3>
            <span className="text-xs text-ink-muted font-mono tabular-nums">
              {run.metadata.bg_mb ?? '?'} MiB BG × {run.metadata.bg_passes ?? '?'} passes · seed {run.metadata.seed ?? '?'}
              {typeof run.metadata.write_percent === 'number' ? ` · ${run.metadata.write_percent}% writes` : ''}
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-hairline bg-canvas text-[11px] font-medium text-ink-muted">
                  <th className="py-2.5 px-4">Policy</th>
                  <th className="py-2.5 px-3">PTX Hint</th>
                  <th className="py-2.5 px-3 text-right">P50 ({unitLabel})</th>
                  <th className="py-2.5 px-3 text-right">Paired Red.</th>
                  <th className="py-2.5 px-3 text-right">Saved (µs)</th>
                  <th className="py-2.5 px-3 text-right">Win %</th>
                  <th className="py-2.5 px-3 text-right">BG GB/s</th>
                  <th className="py-2.5 px-4 text-right">Overlap</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-hairline font-mono text-xs tabular-nums">
                <tr className="bg-surface-subtle/40 text-ink-secondary">
                  <td className="py-2.5 px-4 font-sans font-medium text-ink">FG Solo</td>
                  <td className="py-2.5 px-3 text-ink-muted">ld.global.cg</td>
                  <td className="py-2.5 px-3 text-right">{((run.fg_solo.fg_span_p50_ms ?? 0) * scaleFactor).toFixed(digits)}</td>
                  <td className="py-2.5 px-3 text-right">—</td>
                  <td className="py-2.5 px-3 text-right">—</td>
                  <td className="py-2.5 px-3 text-right">—</td>
                  <td className="py-2.5 px-3 text-right">—</td>
                  <td className="py-2.5 px-4 text-right">—</td>
                </tr>
                {POLICY_KEYS.map((pol) => {
                  const p = run.policies[pol];
                  const isBest = pol === 'BOTH_CS';
                  return (
                    <tr
                      key={pol}
                      className={`hover:bg-surface-subtle/60 transition-colors ${isBest ? 'bg-blue-50/40' : ''}`}
                    >
                      <td className="py-2.5 px-4 font-sans font-semibold text-ink">
                        <span
                          className="inline-block w-2 h-2 rounded-[2px] mr-2 align-middle"
                          style={{ backgroundColor: SERIES_META[pol].color }}
                          aria-hidden="true"
                        />
                        {pol}
                      </td>
                      <td className="py-2.5 px-3 text-ink-muted">{SERIES_META[pol].ptxHint}</td>
                      <td className="py-2.5 px-3 text-right text-ink font-medium">
                        {((p.fg_span_p50_ms ?? 0) * scaleFactor).toFixed(digits)}
                      </td>
                      <td
                        className={`py-2.5 px-3 text-right font-medium ${
                          (p.paired_reduction_p50_pct ?? 0) > 2
                            ? 'text-pol-load'
                            : 'text-ink-secondary'
                        }`}
                      >
                        {pol === 'DEFAULT'
                          ? 'Baseline'
                          : p.paired_reduction_p50_pct !== null
                          ? formatSignedPct(-p.paired_reduction_p50_pct, 2)
                          : 'N/A'}
                      </td>
                      <td className="py-2.5 px-3 text-right text-ink-secondary">
                        {pol === 'DEFAULT'
                          ? '0.0'
                          : p.paired_saving_p50_us !== null
                          ? p.paired_saving_p50_us.toFixed(1)
                          : 'N/A'}
                      </td>
                      <td className="py-2.5 px-3 text-right text-ink-secondary">
                        {pol === 'DEFAULT' ? '—' : `${p.paired_win_pct?.toFixed(0) ?? '0'}%`}
                      </td>
                      <td className="py-2.5 px-3 text-right text-ink">
                        {p.bg_eff_gbps !== null ? formatMs(p.bg_eff_gbps, 2) : 'N/A'}
                      </td>
                      <td className="py-2.5 px-4 text-right text-ink-secondary">
                        {p.overlap_p50_pct !== null ? `${p.overlap_p50_pct.toFixed(0)}%` : 'N/A'}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </div>
  );
}
