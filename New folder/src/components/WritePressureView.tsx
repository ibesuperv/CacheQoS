import { useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { BenchmarkRun, DashboardData, SeriesKey } from '../types/cacheqos';
import {
  SERIES_KEYS,
  SERIES_META,
  computeInteractionDecomposition,
  formatMs,
  formatRegimeLabel,
  formatSignedPct,
  getAvailableSeeds,
  getWritePressureSeries,
} from '../utils/cacheqos';

interface WritePressureViewProps {
  data: DashboardData;
}

const VARIANT_BAR_ORDER: Array<{ key: SeriesKey; label: string }> = [
  { key: 'FG_SOLO', label: 'Solo' },
  { key: 'DEFAULT', label: 'Default' },
  { key: 'LOAD_CS', label: 'Load CS' },
  { key: 'STORE_CS', label: 'Store CS' },
  { key: 'BOTH_CS', label: 'Both CS' },
];

export function WritePressureView({ data }: WritePressureViewProps) {
  const wpSeeds = useMemo(() => {
    const wpRuns = data.runs.filter((r) => r.family === 'write_pressure');
    return getAvailableSeeds(wpRuns);
  }, [data.runs]);

  const [selectedSeed, setSelectedSeed] = useState<number | null>(
    wpSeeds.includes(42) ? 42 : wpSeeds[0] ?? null
  );
  const statKey = 'p50' as const;
  const [selectedWp, setSelectedWp] = useState<number>(100);

  const series = useMemo(
    () => getWritePressureSeries(data.runs, selectedSeed),
    [data.runs, selectedSeed]
  );

  const activeRun: BenchmarkRun | undefined =
    series.find((r) => r.metadata.write_percent === selectedWp) || series[series.length - 1];

  const lineChartData = useMemo(() => {
    return series.map((r) => {
      const wp = r.metadata.write_percent ?? 0;
      const point: Record<string, string | number> = {
        wpLabel: `${wp}%`,
        wp,
      };
      point.FG_SOLO =
        (statKey === 'p50' ? r.fg_solo.fg_span_p50_ms : r.fg_solo.fg_span_p95_ms) ?? 0;
      for (const k of ['DEFAULT', 'LOAD_CS', 'STORE_CS', 'BOTH_CS'] as const) {
        point[k] =
          (statKey === 'p50' ? r.policies[k].fg_span_p50_ms : r.policies[k].fg_span_p95_ms) ?? 0;
      }
      return point;
    });
  }, [series, statKey]);

  const decompChartData = useMemo(() => {
    return series.map((r) => {
      const wp = r.metadata.write_percent ?? 0;
      const d = computeInteractionDecomposition(r);
      return {
        wpLabel: `${wp}% writes`,
        wp,
        loadSoloPct: Number((r.policies.LOAD_CS.paired_reduction_p50_pct ?? 0).toFixed(2)),
        storeSoloPct: Number((r.policies.STORE_CS.paired_reduction_p50_pct ?? 0).toFixed(2)),
        bothTotalPct: Number((r.policies.BOTH_CS.paired_reduction_p50_pct ?? 0).toFixed(2)),
        synergyPct: Number(Math.abs(r.interaction.delta_int_pct_of_default ?? 0).toFixed(2)),
        deltaIntUs: d.pairedDeltaIntUs,
        regime: r.interaction.regime,
      };
    });
  }, [series]);

  // Compute tight Y-axis bounds for the reduction bar chart (eliminates wasted -20% space)
  const { reductionDomain, reductionTicks } = useMemo(() => {
    const allVals = decompChartData.flatMap((d) => [
      d.loadSoloPct,
      d.storeSoloPct,
      d.bothTotalPct,
      d.synergyPct,
    ]);
    const minVal = allVals.length > 0 ? Math.min(0, ...allVals) : 0;
    const maxVal = allVals.length > 0 ? Math.max(...allVals, 10) : 60;
    const top = Math.max(60, Math.ceil((maxVal + 8) / 15) * 15);
    const bottom = minVal < -5 ? Math.floor(minVal / 10) * 10 : minVal < 0 ? -2 : 0;
    const ticks: number[] = [];
    const step = top <= 60 ? 15 : 20;
    for (let t = 0; t <= top; t += step) ticks.push(t);
    if (bottom < -5) ticks.unshift(bottom);
    return { reductionDomain: [bottom, top] as [number, number], reductionTicks: ticks };
  }, [decompChartData]);

  // Shared Y-axis max across all individual variant graphs for honest visual comparison
  const variantMaxMs = useMemo(() => {
    const vals = series.flatMap((r) => {
      const solo = (statKey === 'p50' ? r.fg_solo.fg_span_p50_ms : r.fg_solo.fg_span_p95_ms) ?? 0;
      const pols = (['DEFAULT', 'LOAD_CS', 'STORE_CS', 'BOTH_CS'] as const).map(
        (k) => (statKey === 'p50' ? r.policies[k].fg_span_p50_ms : r.policies[k].fg_span_p95_ms) ?? 0
      );
      return [solo, ...pols];
    });
    const m = vals.length > 0 ? Math.max(...vals) : 4.5;
    return Math.ceil((m * 1.18) / 0.5) * 0.5;
  }, [series, statKey]);

  const variantTicks = useMemo(() => {
    const step = variantMaxMs <= 5 ? 1.5 : 2;
    const out: number[] = [];
    for (let t = 0; t <= variantMaxMs + 0.001; t += step) {
      out.push(Number(t.toFixed(1)));
    }
    return out;
  }, [variantMaxMs]);

  const presentWps = useMemo(
    () => series.map((r) => r.metadata.write_percent ?? 0),
    [series]
  );
  const missing50 = !presentWps.includes(50);

  if (series.length === 0) {
    return (
      <div className="bg-surface border border-hairline rounded-xl p-10 text-center">
        <h2 className="font-display text-lg font-semibold text-ink">No Write-Pressure Runs Found</h2>
        <p className="text-sm text-ink-secondary mt-2 max-w-md mx-auto">
          The loaded JSON does not contain any <span className="font-mono text-xs">write_pressure</span> family sweeps (0% / 25% / 50% / 100%). Upload a Colab output containing those CSVs to inspect the interaction curves.
        </p>
      </div>
    );
  }

  const activeDecomp = activeRun ? computeInteractionDecomposition(activeRun) : null;

  const formatBarLabel = (val: unknown) => {
    const num = Number(val);
    if (!Number.isFinite(num)) return '';
    if (Math.abs(num) < 0.05) return '0%';
    return `${num.toFixed(1)}%`;
  };

  const renderStoreLabel = (props: {
    x?: string | number;
    y?: string | number;
    width?: string | number;
    value?: unknown;
  }) => {
    const x = Number(props.x ?? 0);
    const width = Number(props.width ?? 0);
    const y = Number(props.y ?? 0);
    const val = Number(props.value ?? 0);
    if (!Number.isFinite(val)) return <g />;
    // Always place tiny near-zero / negative labels cleanly above the 0% baseline line so they never touch X-axis text
    const safeY = val < 0 ? y - 8 : y - 6;
    return (
      <text
        x={x + width / 2}
        y={safeY}
        textAnchor="middle"
        fill="#6d28d9"
        fontSize={9.5}
        fontFamily="IBM Plex Mono"
        fontWeight={600}
      >
        {Math.abs(val) < 0.05 ? '0%' : `${val.toFixed(1)}%`}
      </text>
    );
  };

  return (
    <div className="space-y-8">
      {/* Header + Controls */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-hairline pb-5">
        <div>
          <p className="text-xs text-ink-muted mb-1.5">
            Causal Diagnostic · {presentWps.map((w) => `${w}%`).join(' / ')} BG Bulk Writes
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight text-ink">
            Why Load and Store Hints Are Super-Additive
          </h1>
          <p className="text-sm text-ink-secondary mt-2 max-w-2xl leading-relaxed">
            Holding background memory footprint constant (64 MiB × 32 passes), sweeping bulk-write percentage proves that{' '}
            <span className="font-mono text-xs text-ink">STORE_CS</span> alone yields near-zero relief (~0%). Its gain activates only after{' '}
            <span className="font-mono text-xs text-ink">LOAD_CS</span> stops read lines from thrashing L2.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          {wpSeeds.length > 1 && (
            <div className="inline-flex items-center p-0.5 bg-surface-subtle rounded-lg border border-hairline">
              {wpSeeds.map((sd) => (
                <button
                  key={sd}
                  type="button"
                  onClick={() => setSelectedSeed(sd)}
                  className={`px-2.5 py-1.5 text-xs font-mono font-medium rounded-md transition-colors cursor-pointer ${
                    selectedSeed === sd ? 'bg-surface text-ink shadow-xs' : 'text-ink-secondary hover:text-ink'
                  }`}
                >
                  seed {sd}
                </button>
              ))}
            </div>
          )}

        </div>
      </div>

      {/* Main Comparison Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-6 bg-surface border border-hairline rounded-xl p-5">
          <div className="flex items-baseline justify-between gap-2 mb-4">
            <div>
              <h2 className="text-sm font-semibold text-ink">
                FG {statKey.toUpperCase()} GPU Block-Span vs BG Write Ratio
              </h2>
              <p className="text-xs text-ink-muted mt-0.5">
                Seeds kept strictly separate (seed {selectedSeed ?? 'all'}) · ms, lower is better
              </p>
            </div>
          </div>

          <div className="h-[320px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={lineChartData} margin={{ top: 12, right: 20, left: 6, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis
                  dataKey="wpLabel"
                  tick={{ fontSize: 12, fill: '#475569', fontFamily: 'IBM Plex Mono' }}
                  axisLine={{ stroke: '#cbd5e1' }}
                  tickLine={false}
                />
                <YAxis
                  domain={[1.5, 4.5]}
                  ticks={[1.5, 2, 2.5, 3, 3.5, 4, 4.5]}
                  tickFormatter={(v) => Number(v).toFixed(1)}
                  tick={{ fontSize: 11, fill: '#64748b', fontFamily: 'IBM Plex Mono' }}
                  axisLine={false}
                  tickLine={false}
                  unit=" ms"
                  width={64}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#ffffff',
                    border: '1px solid #cbd5e1',
                    borderRadius: '8px',
                    fontSize: '12px',
                    fontFamily: 'IBM Plex Mono',
                  }}
                  formatter={(value, name) => [
                    `${Number(value).toFixed(3)} ms`,
                    SERIES_META[name as SeriesKey]?.label || String(name),
                  ]}
                />
                <Legend wrapperStyle={{ fontSize: '11.5px', paddingTop: '10px' }} />
                {SERIES_KEYS.map((key) => (
                  <Line
                    key={key}
                    type="monotone"
                    dataKey={key}
                    name={key}
                    stroke={SERIES_META[key].color}
                    strokeWidth={key === 'BOTH_CS' ? 2.8 : 2}
                    strokeDasharray={key === 'FG_SOLO' ? '5 4' : undefined}
                    dot={{ r: key === 'BOTH_CS' ? 5 : 4, strokeWidth: 1.5, fill: '#ffffff' }}
                    activeDot={{ r: 6 }}
                    isAnimationActive={false}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="lg:col-span-6 bg-surface border border-hairline rounded-xl p-5">
          <div className="mb-4">
            <h2 className="text-sm font-semibold text-ink">
              Paired Latency Reduction &amp; Interaction Gain (%)
            </h2>
            <p className="text-xs text-ink-muted mt-0.5">
              Higher is better · values directly labeled (negative = slightly slower than DEFAULT)
            </p>
          </div>

          <div className="h-[320px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={decompChartData}
                margin={{ top: 22, right: 12, left: 0, bottom: 8 }}
                barGap={4}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis
                  dataKey="wpLabel"
                  tick={{ fontSize: 11.5, fill: '#475569' }}
                  axisLine={{ stroke: '#cbd5e1' }}
                  tickLine={false}
                  tickMargin={6}
                />
                <YAxis
                  domain={reductionDomain}
                  ticks={reductionTicks}
                  tick={{ fontSize: 11, fill: '#64748b', fontFamily: 'IBM Plex Mono' }}
                  axisLine={false}
                  tickLine={false}
                  unit="%"
                  width={46}
                />
                <ReferenceLine y={0} stroke="#64748b" strokeWidth={1} />
                <Tooltip
                  cursor={{ fill: '#f1f5f9' }}
                  contentStyle={{
                    backgroundColor: '#ffffff',
                    border: '1px solid #cbd5e1',
                    borderRadius: '8px',
                    fontSize: '12px',
                    fontFamily: 'IBM Plex Mono',
                  }}
                  formatter={(value, name) => [`${Number(value).toFixed(2)}%`, String(name)]}
                />
                <Legend
                  content={() => (
                    <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1.5 pt-3 text-[11px] text-ink-secondary">
                      <span className="inline-flex items-center gap-1.5">
                        <span className="w-2.5 h-2.5 rounded-[2px] bg-[#0f766e]" aria-hidden="true" />
                        LOAD_CS alone
                      </span>
                      <span className="inline-flex items-center gap-1.5">
                        <span className="w-2.5 h-2.5 rounded-[2px] bg-[#6d28d9]" aria-hidden="true" />
                        STORE_CS alone
                      </span>
                      <span className="inline-flex items-center gap-1.5">
                        <span className="w-2.5 h-2.5 rounded-[2px] bg-[#1d4ed8]" aria-hidden="true" />
                        BOTH_CS total
                      </span>
                      <span className="inline-flex items-center gap-1.5">
                        <span className="w-2.5 h-2.5 rounded-[2px] bg-[#d95f02]" aria-hidden="true" />
                        |Δint| synergy
                      </span>
                    </div>
                  )}
                />
                <Bar dataKey="loadSoloPct" name="LOAD_CS alone" fill="#0f766e" radius={[3, 3, 0, 0]} maxBarSize={26} isAnimationActive={false}>
                  <LabelList
                    dataKey="loadSoloPct"
                    position="top"
                    formatter={formatBarLabel}
                    style={{ fontSize: 9.5, fill: '#0f766e', fontFamily: 'IBM Plex Mono', fontWeight: 600 }}
                  />
                </Bar>
                <Bar dataKey="storeSoloPct" name="STORE_CS alone" fill="#6d28d9" radius={[3, 3, 0, 0]} maxBarSize={26} isAnimationActive={false}>
                  <LabelList dataKey="storeSoloPct" content={renderStoreLabel} />
                </Bar>
                <Bar dataKey="bothTotalPct" name="BOTH_CS total" fill="#1d4ed8" radius={[3, 3, 0, 0]} maxBarSize={26} isAnimationActive={false}>
                  <LabelList
                    dataKey="bothTotalPct"
                    position="top"
                    formatter={formatBarLabel}
                    style={{ fontSize: 9.5, fill: '#1d4ed8', fontFamily: 'IBM Plex Mono', fontWeight: 600 }}
                  />
                </Bar>
                <Bar dataKey="synergyPct" name="|Δint| synergy" fill="#d95f02" radius={[3, 3, 0, 0]} maxBarSize={26} isAnimationActive={false}>
                  <LabelList
                    dataKey="synergyPct"
                    position="top"
                    formatter={formatBarLabel}
                    style={{ fontSize: 9.5, fill: '#c2410c', fontFamily: 'IBM Plex Mono', fontWeight: 600 }}
                  />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Separate Individual Graph per Write-Pressure Variant */}
      <section className="space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-baseline justify-between gap-2">
          <div>
            <h2 className="font-display text-lg font-bold text-ink">
              Separate Graph per Write-Pressure Variant ({statKey.toUpperCase()} ms)
            </h2>
            <p className="text-xs text-ink-muted mt-0.5">
              Shared {variantMaxMs.toFixed(1)} ms Y-axis across all cards for fair comparison · click a card to inspect its Δint math below
            </p>
          </div>
          {missing50 && (
            <span className="font-mono text-[11px] text-ink-muted">
              Measured in JSON: {presentWps.map((w) => `${w}%`).join(', ')} (no 50% run exported)
            </span>
          )}
        </div>

        <div
          className={`grid grid-cols-1 gap-5 ${
            series.length >= 4 ? 'md:grid-cols-2' : 'md:grid-cols-3'
          }`}
        >
          {series.map((r) => {
            const wp = r.metadata.write_percent ?? 0;
            const isSelected = activeRun?.run_id === r.run_id;
            const soloVal = (statKey === 'p50' ? r.fg_solo.fg_span_p50_ms : r.fg_solo.fg_span_p95_ms) ?? 0;

            const cardData = VARIANT_BAR_ORDER.map(({ key, label }) => {
              const rawVal =
                key === 'FG_SOLO'
                  ? soloVal
                  : (statKey === 'p50' ? r.policies[key].fg_span_p50_ms : r.policies[key].fg_span_p95_ms) ?? 0;
              return {
                label,
                key,
                value: Number(rawVal.toFixed(4)),
                color: SERIES_META[key].color,
              };
            });

            return (
              <div
                key={r.run_id}
                role="button"
                tabIndex={0}
                onClick={() => setSelectedWp(wp)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    setSelectedWp(wp);
                  }
                }}
                className={`bg-surface rounded-xl p-5 border transition-colors cursor-pointer text-left ${
                  isSelected
                    ? 'border-accent ring-1 ring-accent/25'
                    : 'border-hairline hover:border-hairline-strong'
                }`}
              >
                <div className="flex items-baseline justify-between gap-2 mb-3">
                  <div>
                    <h3 className="font-display text-sm font-bold text-ink">
                      {wp}% Bulk Writes
                    </h3>
                    <p className="font-mono text-[11px] text-ink-muted tabular-nums mt-0.5">
                      {r.run_id} · n = {r.policies.BOTH_CS.n}
                    </p>
                  </div>
                  <span className="font-mono text-[11px] font-semibold text-pol-both tabular-nums">
                    -{r.policies.BOTH_CS.paired_reduction_p50_pct?.toFixed(1)}%
                  </span>
                </div>

                <div className="h-[220px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={cardData} margin={{ top: 20, right: 6, left: -6, bottom: 2 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                      <XAxis
                        dataKey="label"
                        tick={{ fontSize: 10.5, fill: '#475569' }}
                        axisLine={{ stroke: '#cbd5e1' }}
                        tickLine={false}
                      />
                      <YAxis
                        domain={[0, variantMaxMs]}
                        ticks={variantTicks}
                        tick={{ fontSize: 10, fill: '#64748b', fontFamily: 'IBM Plex Mono' }}
                        axisLine={false}
                        tickLine={false}
                        tickFormatter={(v) => Number(v).toFixed(1)}
                        width={36}
                      />
                      <ReferenceLine y={soloVal} stroke="#475569" strokeDasharray="4 3" strokeWidth={1.2} />
                      <Tooltip
                        cursor={{ fill: '#f1f5f9' }}
                        contentStyle={{
                          backgroundColor: '#ffffff',
                          border: '1px solid #cbd5e1',
                          borderRadius: '8px',
                          fontSize: '11.5px',
                          fontFamily: 'IBM Plex Mono',
                        }}
                        formatter={(val) => [`${Number(val).toFixed(3)} ms`, `${statKey.toUpperCase()} Latency`]}
                      />
                      <Bar dataKey="value" radius={[3, 3, 0, 0]} maxBarSize={32} isAnimationActive={false}>
                        {cardData.map((entry) => (
                          <Cell key={entry.key} fill={entry.color} />
                        ))}
                        <LabelList
                          dataKey="value"
                          position="top"
                          formatter={(v: unknown) => Number(v).toFixed(2)}
                          style={{ fontSize: 9.5, fill: '#334155', fontFamily: 'IBM Plex Mono', fontWeight: 600 }}
                        />
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>

                <div className="mt-3 pt-3 border-t border-hairline flex items-center justify-between gap-2 text-[11px] font-mono tabular-nums">
                  <span className="text-ink-muted">
                    Δint: <strong className="text-ink">{r.interaction.delta_int_p50_us?.toFixed(1)} µs</strong>
                  </span>
                  <span
                    className={
                      r.interaction.regime === 'super_additive'
                        ? 'font-sans font-medium text-pol-both'
                        : 'font-sans font-medium text-ink-secondary'
                    }
                  >
                    {formatRegimeLabel(r.interaction.regime)}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Interactive 2x2 Factorial Contrast Calculator */}
      {activeRun && activeDecomp && (
        <section className="bg-surface border border-hairline rounded-xl p-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-hairline">
            <div>
              <h2 className="text-sm font-semibold text-ink">
                Interactive 2×2 Factorial Contrast (Δint)
              </h2>
              <p className="text-xs text-ink-muted mt-0.5 font-mono">
                Δint = BOTH_CS − LOAD_CS − STORE_CS + DEFAULT · Negative = super-additive reduction
              </p>
            </div>
            <div className="inline-flex items-center p-0.5 bg-surface-subtle rounded-lg border border-hairline">
              {series.map((r) => {
                const wp = r.metadata.write_percent ?? 0;
                const active = activeRun.run_id === r.run_id;
                return (
                  <button
                    key={r.run_id}
                    type="button"
                    onClick={() => setSelectedWp(wp)}
                    className={`px-3 py-1.5 text-xs font-mono font-medium rounded-md transition-colors cursor-pointer ${
                      active ? 'bg-surface text-ink shadow-xs' : 'text-ink-secondary hover:text-ink'
                    }`}
                  >
                    {wp}% writes
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-5 gap-4 pt-5 items-center">
            <div className="p-3.5 bg-canvas rounded-lg border border-hairline">
              <div className="text-[11px] text-pol-both font-medium">BOTH_CS</div>
              <div className="font-mono text-lg font-semibold text-ink tabular-nums mt-0.5">
                {formatMs(activeDecomp.bothMs, 3)} ms
              </div>
            </div>
            <div className="p-3.5 bg-canvas rounded-lg border border-hairline">
              <div className="text-[11px] text-pol-load font-medium">− LOAD_CS</div>
              <div className="font-mono text-lg font-semibold text-ink tabular-nums mt-0.5">
                {formatMs(activeDecomp.loadMs, 3)} ms
              </div>
            </div>
            <div className="p-3.5 bg-canvas rounded-lg border border-hairline">
              <div className="text-[11px] text-pol-store font-medium">− STORE_CS</div>
              <div className="font-mono text-lg font-semibold text-ink tabular-nums mt-0.5">
                {formatMs(activeDecomp.storeMs, 3)} ms
              </div>
            </div>
            <div className="p-3.5 bg-canvas rounded-lg border border-hairline">
              <div className="text-[11px] text-pol-default font-medium">+ DEFAULT</div>
              <div className="font-mono text-lg font-semibold text-ink tabular-nums mt-0.5">
                {formatMs(activeDecomp.defaultMs, 3)} ms
              </div>
            </div>
            <div className="col-span-2 sm:col-span-1 p-3.5 bg-blue-50/60 rounded-lg border border-blue-200">
              <div className="text-[11px] text-pol-both font-semibold">Paired Δint (P50)</div>
              <div className="font-mono text-lg font-bold text-pol-both tabular-nums mt-0.5">
                {activeDecomp.pairedDeltaIntUs > 0 ? '+' : ''}
                {activeDecomp.pairedDeltaIntUs.toFixed(1)} µs
              </div>
              <div className="font-mono text-[11px] text-ink-secondary tabular-nums">
                {formatSignedPct(activeDecomp.pairedDeltaIntPct, 2)} · {formatRegimeLabel(activeRun.interaction.regime)}
              </div>
            </div>
          </div>

          <p className="text-xs text-ink-secondary leading-relaxed mt-4 pt-4 border-t border-hairline">
            {activeRun.metadata.write_percent === 0 && (
              <>At <strong>0% writes</strong>, there are no bulk dirty store lines competing in L2: <span className="font-mono">LOAD_CS</span> alone restores full <span className="font-mono">FG_SOLO</span> latency ({formatMs(activeRun.policies.LOAD_CS.fg_span_p50_ms)} vs {formatMs(activeRun.fg_solo.fg_span_p50_ms)} ms), so <span className="font-mono">Δint</span> is near zero ({activeRun.interaction.delta_int_p50_us?.toFixed(1)} µs, near-additive).</>
            )}
            {activeRun.metadata.write_percent === 25 && (
              <>At <strong>25% writes</strong>, default streaming loads cause most interference, yet dirty write-back lines remain a secondary bottleneck: <span className="font-mono">BOTH_CS</span> cuts latency by <strong>-{activeRun.policies.BOTH_CS.paired_reduction_p50_pct?.toFixed(2)}%</strong> ({formatMs(activeRun.policies.BOTH_CS.fg_span_p50_ms)} ms, restoring solo performance) with a paired super-additive bonus of <strong>{activeRun.interaction.delta_int_p50_us?.toFixed(1)} µs</strong>.</>
            )}
            {activeRun.metadata.write_percent === 50 && (
              <>At <strong>50% writes</strong>, half of background passes emit dirty store lines: <span className="font-mono">BOTH_CS</span> reduces latency by <strong>-{activeRun.policies.BOTH_CS.paired_reduction_p50_pct?.toFixed(2)}%</strong> with a paired interaction of <strong>{activeRun.interaction.delta_int_p50_us?.toFixed(1)} µs</strong> ({formatRegimeLabel(activeRun.interaction.regime)}).</>
            )}
            {activeRun.metadata.write_percent === 100 && (
              <>At <strong>100% writes</strong>, dirty bulk stores saturate L2 eviction bandwidth once reads are demoted: <span className="font-mono">LOAD_CS</span> degrades to {formatMs(activeRun.policies.LOAD_CS.fg_span_p50_ms)} ms, whereas <span className="font-mono">BOTH_CS</span> holds P50 at {formatMs(activeRun.policies.BOTH_CS.fg_span_p50_ms)} ms with a <strong>{activeRun.interaction.delta_int_p50_us?.toFixed(1)} µs</strong> ({activeRun.interaction.delta_int_pct_of_default?.toFixed(2)}%) super-additive synergy.</>
            )}
          </p>
        </section>
      )}

      {/* Sweep Summary Table */}
      <div className="bg-surface border border-hairline rounded-xl overflow-hidden">
        <div className="px-5 py-3.5 border-b border-hairline">
          <h3 className="text-sm font-semibold text-ink">Write-Pressure Sweep Results</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-hairline bg-canvas text-[11px] font-medium text-ink-muted">
                <th className="py-2.5 px-4">Bulk Writes</th>
                <th className="py-2.5 px-3 text-right">FG Solo</th>
                <th className="py-2.5 px-3 text-right">DEFAULT</th>
                <th className="py-2.5 px-3 text-right">LOAD_CS</th>
                <th className="py-2.5 px-3 text-right">STORE_CS</th>
                <th className="py-2.5 px-3 text-right">BOTH_CS</th>
                <th className="py-2.5 px-3 text-right">Δint (P50)</th>
                <th className="py-2.5 px-3 text-right">Δint %</th>
                <th className="py-2.5 px-4">Regime</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-hairline font-mono text-xs tabular-nums">
              {series.map((r) => (
                <tr key={r.run_id} className="hover:bg-surface-subtle/50 transition-colors">
                  <td className="py-2.5 px-4 font-sans font-semibold text-ink">{r.metadata.write_percent}%</td>
                  <td className="py-2.5 px-3 text-right text-ink-secondary">{formatMs(r.fg_solo.fg_span_p50_ms)} ms</td>
                  <td className="py-2.5 px-3 text-right text-ink">{formatMs(r.policies.DEFAULT.fg_span_p50_ms)} ms</td>
                  <td className="py-2.5 px-3 text-right text-pol-load">{formatMs(r.policies.LOAD_CS.fg_span_p50_ms)} ms</td>
                  <td className="py-2.5 px-3 text-right text-pol-store">{formatMs(r.policies.STORE_CS.fg_span_p50_ms)} ms</td>
                  <td className="py-2.5 px-3 text-right text-pol-both font-semibold">{formatMs(r.policies.BOTH_CS.fg_span_p50_ms)} ms</td>
                  <td className="py-2.5 px-3 text-right text-ink">
                    {r.interaction.delta_int_p50_us?.toFixed(1)} µs
                  </td>
                  <td className="py-2.5 px-3 text-right text-ink-secondary">
                    {formatSignedPct(r.interaction.delta_int_pct_of_default, 2)}
                  </td>
                  <td className="py-2.5 px-4 font-sans text-xs text-ink">
                    {formatRegimeLabel(r.interaction.regime)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
