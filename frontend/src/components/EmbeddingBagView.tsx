import { useMemo } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Legend,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { DashboardData, PolicyKey } from '../types/cacheqos';
import { POLICY_KEYS, SERIES_META, formatRegimeLabel, formatSignedPct } from '../utils/cacheqos';

interface EmbeddingBagViewProps {
  data: DashboardData;
}

export function EmbeddingBagView({ data }: EmbeddingBagViewProps) {
  const hsRuns = useMemo(() => {
    return data.runs
      .filter((r) => r.family === 'embedding_headstart' || r.family === 'embedding_bag')
      .sort((a, b) => (a.metadata.requested_fg_delay_us ?? 0) - (b.metadata.requested_fg_delay_us ?? 0));
  }, [data.runs]);

  const d0Run = hsRuns.find((r) => (r.metadata.requested_fg_delay_us ?? 0) === 0) || hsRuns[0];
  const d1000Run = hsRuns.find((r) => (r.metadata.requested_fg_delay_us ?? 0) === 1000);

  const comparisonData = useMemo(() => {
    if (!d0Run) return [];
    const items = [
      {
        policy: 'FG Solo',
        key: 'FG_SOLO',
        d0: Number(((d0Run.fg_solo.fg_span_p50_ms ?? 0) * 1000).toFixed(1)),
        d1000: d1000Run ? Number(((d1000Run.fg_solo.fg_span_p50_ms ?? 0) * 1000).toFixed(1)) : 0,
      },
      ...POLICY_KEYS.map((pol) => ({
        policy: SERIES_META[pol].shortLabel,
        key: pol,
        d0: Number(((d0Run.policies[pol].fg_span_p50_ms ?? 0) * 1000).toFixed(1)),
        d1000: d1000Run ? Number(((d1000Run.policies[pol].fg_span_p50_ms ?? 0) * 1000).toFixed(1)) : 0,
      })),
    ];
    return items;
  }, [d0Run, d1000Run]);

  if (hsRuns.length === 0) {
    return (
      <div className="bg-surface border border-hairline rounded-xl p-10 text-center">
        <h2 className="font-display text-lg font-semibold text-ink">No Embedding-Bag Runs Found</h2>
        <p className="text-sm text-ink-secondary mt-2 max-w-md mx-auto">
          The active dataset does not include <span className="font-mono text-xs">embedding_headstart</span> or <span className="font-mono text-xs">embedding_bag</span> runs.
        </p>
      </div>
    );
  }

  const m = d0Run.metadata;
  const soloUs = (d0Run.fg_solo.fg_span_p50_ms ?? 0) * 1000;

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="border-b border-hairline pb-5">
        <p className="text-xs text-ink-muted mb-1.5">Application-Kernel Validation · FP32 Embedding-Bag Sum</p>
        <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight text-ink">
          BG Head-Start Control on a Real ML Kernel
        </h1>
        <p className="text-sm text-ink-secondary mt-2 max-w-3xl leading-relaxed">
          Beyond synthetic microbenchmarks, we evaluate a warp-per-bag recommendation-style FP32 Embedding-Bag sum kernel while delaying foreground launch by{' '}
          <span className="font-mono text-xs text-ink">0 µs</span> vs <span className="font-mono text-xs text-ink">1000 µs</span>.
          Once the background writer warms up L2 first, <span className="font-mono text-xs text-ink">LOAD_CS</span> collapses to noise — only <span className="font-mono text-xs text-ink">BOTH_CS</span> preserves protection.
        </p>
      </div>

      {/* Headline Comparison Cards */}
      {d0Run && d1000Run && (
        <section className="grid grid-cols-1 md:grid-cols-3 border border-hairline rounded-xl bg-surface divide-y md:divide-y-0 md:divide-x divide-hairline overflow-hidden">
          <div className="p-5">
            <div className="text-xs text-ink-muted">LOAD_CS Under 1 ms Head-Start</div>
            <div className="mt-2 flex items-baseline gap-2 font-mono tabular-nums">
              <span className="text-xl font-semibold text-pol-load">
                -{d0Run.policies.LOAD_CS.paired_reduction_p50_pct?.toFixed(2)}%
              </span>
              <span className="text-ink-muted">→</span>
              <span className="text-xl font-semibold text-pol-default">
                {formatSignedPct(-(d1000Run.policies.LOAD_CS.paired_reduction_p50_pct ?? 0), 2)}
              </span>
            </div>
            <div className="font-mono text-[11px] text-ink-secondary tabular-nums mt-1.5">
              Drops from {d0Run.policies.LOAD_CS.paired_saving_p50_us?.toFixed(1)} µs saved → {d1000Run.policies.LOAD_CS.paired_saving_p50_us?.toFixed(1)} µs (noise)
            </div>
          </div>

          <div className="p-5">
            <div className="text-xs text-ink-muted">BOTH_CS Under 1 ms Head-Start</div>
            <div className="mt-2 flex items-baseline gap-2 font-mono tabular-nums">
              <span className="text-xl font-semibold text-pol-both">
                -{d0Run.policies.BOTH_CS.paired_reduction_p50_pct?.toFixed(2)}%
              </span>
              <span className="text-ink-muted">→</span>
              <span className="text-xl font-semibold text-pol-both">
                -{d1000Run.policies.BOTH_CS.paired_reduction_p50_pct?.toFixed(2)}%
              </span>
            </div>
            <div className="font-mono text-[11px] text-ink-secondary tabular-nums mt-1.5">
              Holds steady: {d0Run.policies.BOTH_CS.paired_saving_p50_us?.toFixed(1)} µs → {d1000Run.policies.BOTH_CS.paired_saving_p50_us?.toFixed(1)} µs saved
            </div>
          </div>

          <div className="p-5">
            <div className="text-xs text-ink-muted">Interaction Shift (Δint)</div>
            <div className="mt-2 flex items-baseline gap-2 font-mono tabular-nums">
              <span className="text-xl font-semibold text-ink">
                {d0Run.interaction.delta_int_p50_us?.toFixed(1)} µs
              </span>
              <span className="text-ink-muted">→</span>
              <span className="text-xl font-semibold text-pol-both">
                {d1000Run.interaction.delta_int_p50_us?.toFixed(1)} µs
              </span>
            </div>
            <div className="font-mono text-[11px] text-ink-secondary tabular-nums mt-1.5">
              {formatSignedPct(d0Run.interaction.delta_int_pct_of_default, 2)} → {formatSignedPct(d1000Run.interaction.delta_int_pct_of_default, 2)} ({formatRegimeLabel(d1000Run.interaction.regime)})
            </div>
          </div>
        </section>
      )}

      {/* Full-Width Latency Comparison Chart */}
      <div className="bg-surface border border-hairline rounded-xl p-5">
        <div className="flex flex-wrap items-baseline justify-between gap-2 mb-4">
          <div>
            <h2 className="text-sm font-semibold text-ink">
              Batch Kernel P50 Latency: 0 µs vs 1000 µs BG Head-Start
            </h2>
            <p className="text-xs text-ink-muted mt-0.5">
              Measured in microseconds (µs) · lower is better · dashed line marks FG Solo ({soloUs.toFixed(1)} µs)
            </p>
          </div>
          <span className="font-mono text-[11px] text-ink-muted tabular-nums">
            n = {d0Run.policies.BOTH_CS.n} / policy
          </span>
        </div>
        <div className="h-[320px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={comparisonData} margin={{ top: 24, right: 20, left: 4, bottom: 4 }} barGap={6}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
              <XAxis
                dataKey="policy"
                tick={{ fontSize: 12, fill: '#475569' }}
                axisLine={{ stroke: '#cbd5e1' }}
                tickLine={false}
              />
              <YAxis
                domain={[0, 120]}
                ticks={[0, 30, 60, 90, 120]}
                tick={{ fontSize: 11, fill: '#64748b', fontFamily: 'IBM Plex Mono' }}
                axisLine={false}
                tickLine={false}
                unit=" µs"
                width={56}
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
                formatter={(value, name) => [
                  `${Number(value).toFixed(1)} µs`,
                  name === 'd0' ? '0 µs delay (actual ~10 µs)' : '1000 µs delay (actual ~1010 µs)',
                ]}
              />
              <Legend
                wrapperStyle={{ fontSize: '11.5px', paddingTop: '10px' }}
                formatter={(v) => (v === 'd0' ? '0 µs delay' : '1000 µs head-start')}
              />
              <ReferenceLine y={soloUs} stroke="#475569" strokeDasharray="4 4" strokeWidth={1.4} />
              <Bar dataKey="d0" name="d0" fill="#64748b" radius={[4, 4, 0, 0]} maxBarSize={44} isAnimationActive={false}>
                <LabelList
                  dataKey="d0"
                  position="top"
                  formatter={(v: unknown) => `${Number(v).toFixed(1)}`}
                  style={{ fontSize: 10.5, fill: '#475569', fontFamily: 'IBM Plex Mono', fontWeight: 600 }}
                />
              </Bar>
              {d1000Run && (
                <Bar dataKey="d1000" name="d1000" fill="#1d4ed8" radius={[4, 4, 0, 0]} maxBarSize={44} isAnimationActive={false}>
                  <LabelList
                    dataKey="d1000"
                    position="top"
                    formatter={(v: unknown) => `${Number(v).toFixed(1)}`}
                    style={{ fontSize: 10.5, fill: '#1d4ed8', fontFamily: 'IBM Plex Mono', fontWeight: 600 }}
                  />
                </Bar>
              )}
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Head-Start Timing Verification + Workload Spec */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 bg-surface border border-hairline rounded-xl overflow-hidden">
          <div className="px-5 py-3.5 border-b border-hairline">
            <h3 className="text-sm font-semibold text-ink">Measured GPU-Side BG Head-Start (min / P50 / max, µs)</h3>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-hairline bg-canvas text-[11px] font-medium text-ink-muted">
                  <th className="py-2.5 px-4">Run</th>
                  <th className="py-2.5 px-3">Policy</th>
                  <th className="py-2.5 px-3 text-right">Target</th>
                  <th className="py-2.5 px-3 text-right">Actual Min</th>
                  <th className="py-2.5 px-3 text-right">Actual P50</th>
                  <th className="py-2.5 px-4 text-right">Actual Max</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-hairline font-mono text-xs tabular-nums">
                {hsRuns.flatMap((r) =>
                  POLICY_KEYS.map((pol) => {
                    const p = r.policies[pol];
                    return (
                      <tr key={`${r.run_id}-${pol}`} className="hover:bg-surface-subtle/50 transition-colors">
                        <td className="py-2 px-4 text-ink-secondary">{r.metadata.requested_fg_delay_us ?? 0} µs</td>
                        <td className="py-2 px-3 font-sans font-medium text-ink">{pol}</td>
                        <td className="py-2 px-3 text-right text-ink-muted">{r.metadata.requested_fg_delay_us ?? 0} µs</td>
                        <td className="py-2 px-3 text-right text-ink-secondary">{p.headstart_us_min?.toFixed(1) ?? '—'}</td>
                        <td className="py-2 px-3 text-right text-ink font-medium">{p.headstart_us_p50?.toFixed(1) ?? '—'}</td>
                        <td className="py-2 px-4 text-right text-ink-secondary">{p.headstart_us_max?.toFixed(1) ?? '—'}</td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="lg:col-span-5 bg-surface border border-hairline rounded-xl p-5 flex flex-col justify-between">
          <div>
            <h3 className="text-sm font-semibold text-ink mb-3">Workload Specification</h3>
            <dl className="divide-y divide-hairline text-xs">
              <div className="py-2.5 flex justify-between gap-4">
                <dt className="text-ink-muted">Kernel</dt>
                <dd className="font-mono text-ink text-right">embedding_bag_sum_fp32</dd>
              </div>
              <div className="py-2.5 flex justify-between gap-4">
                <dt className="text-ink-muted">Table Dimensions</dt>
                <dd className="font-mono text-ink tabular-nums">{m.num_rows?.toLocaleString() ?? '4,096'} rows × {m.emb_dim ?? 128} dims</dd>
              </div>
              <div className="py-2.5 flex justify-between gap-4">
                <dt className="text-ink-muted">Table Allocation</dt>
                <dd className="font-mono text-ink tabular-nums">
                  {m.fg_table_bytes ? (m.fg_table_bytes / (1024 * 1024)).toFixed(2) : '2.00'} MiB (fits in 4 MiB L2)
                </dd>
              </div>
              <div className="py-2.5 flex justify-between gap-4">
                <dt className="text-ink-muted">Batch Shape</dt>
                <dd className="font-mono text-ink tabular-nums">{m.num_bags?.toLocaleString() ?? '1,024'} bags × {m.bag_size ?? 64} entries</dd>
              </div>
              <div className="py-2.5 flex justify-between gap-4">
                <dt className="text-ink-muted">Logical Table Reads</dt>
                <dd className="font-mono text-ink tabular-nums">
                  {m.fg_logical_table_read_bytes_per_batch
                    ? (m.fg_logical_table_read_bytes_per_batch / (1024 * 1024)).toFixed(1)
                    : '32.0'}{' '}
                  MiB / batch
                </dd>
              </div>
              <div className="py-2.5 flex justify-between gap-4">
                <dt className="text-ink-muted">Reference Check</dt>
                <dd className="font-mono text-ink text-right">Exact CPU int32 sum / 256.0f</dd>
              </div>
            </dl>
          </div>
          <p className="text-[11px] text-ink-muted leading-relaxed mt-4 pt-3 border-t border-hairline">
            The <span className="font-mono">fg_delay_kernel</span> runs before <span className="font-mono">cudaEventRecord(fg_start)</span> on the foreground stream so delay spin-wait time is strictly excluded from reported FG latencies.
          </p>
        </div>
      </div>
    </div>
  );
}
