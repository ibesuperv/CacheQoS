import type {
  BenchmarkRun,
  DashboardData,
  InteractionRegime,
  PolicyKey,
  SeriesKey,
} from '../types/cacheqos';

export const POLICY_KEYS: PolicyKey[] = ['DEFAULT', 'LOAD_CS', 'STORE_CS', 'BOTH_CS'];
export const SERIES_KEYS: SeriesKey[] = ['FG_SOLO', 'DEFAULT', 'LOAD_CS', 'STORE_CS', 'BOTH_CS'];

export const SERIES_META: Record<
  SeriesKey,
  { label: string; shortLabel: string; color: string; ptxHint: string; sassHint: string }
> = {
  FG_SOLO: {
    label: 'FG Solo',
    shortLabel: 'FG Solo',
    color: '#475569',
    ptxHint: 'ld.global.cg',
    sassHint: 'LDG.E.STRONG.GPU',
  },
  DEFAULT: {
    label: 'DEFAULT',
    shortLabel: 'Default',
    color: '#d95f02',
    ptxHint: 'ld.ca / st.wb',
    sassHint: 'LDG/STG.E.STRONG.CTA',
  },
  LOAD_CS: {
    label: 'LOAD_CS',
    shortLabel: 'Load CS',
    color: '#0f766e',
    ptxHint: 'ld.cs / st.wb',
    sassHint: 'LDG.E.EF.SYS / STG.CTA',
  },
  STORE_CS: {
    label: 'STORE_CS',
    shortLabel: 'Store CS',
    color: '#6d28d9',
    ptxHint: 'ld.ca / st.cs',
    sassHint: 'LDG.CTA / STG.E.EF.SYS',
  },
  BOTH_CS: {
    label: 'BOTH_CS',
    shortLabel: 'Both CS',
    color: '#1d4ed8',
    ptxHint: 'ld.cs / st.cs',
    sassHint: 'LDG/STG.E.EF.SYS',
  },
};

export const FAMILY_LABELS: Record<string, string> = {
  synthetic_main: 'Synthetic Main',
  synthetic_fgsweep: 'FG Size Sweep',
  synthetic_reuse: 'BG Reuse Probe',
  write_pressure: 'Write Pressure',
  embedding_bag: 'Embedding Bag',
  embedding_headstart: 'Embedding Head-Start',
  other: 'Other',
};

export function parseDashboardData(raw: unknown): { ok: true; data: DashboardData } | { ok: false; error: string } {
  if (!raw || typeof raw !== 'object') {
    return { ok: false, error: 'Root JSON value must be an object.' };
  }
  const obj = raw as Record<string, unknown>;
  if (!Array.isArray(obj.runs) || obj.runs.length === 0) {
    return { ok: false, error: 'JSON must contain a non-empty "runs" array exported by analyze_and_export.py.' };
  }

  for (let i = 0; i < obj.runs.length; i++) {
    const run = obj.runs[i] as Record<string, unknown>;
    if (!run || typeof run !== 'object' || typeof run.run_id !== 'string') {
      return { ok: false, error: `Run entry at index ${i} is missing a string "run_id".` };
    }
    if (!run.fg_solo || typeof run.fg_solo !== 'object') {
      return { ok: false, error: `Run "${run.run_id}" is missing "fg_solo" metrics.` };
    }
    if (!run.policies || typeof run.policies !== 'object') {
      return { ok: false, error: `Run "${run.run_id}" is missing "policies" metrics.` };
    }
    const pols = run.policies as Record<string, unknown>;
    for (const key of POLICY_KEYS) {
      if (!pols[key] || typeof pols[key] !== 'object') {
        return { ok: false, error: `Run "${run.run_id}" is missing policy "${key}".` };
      }
    }
    if (!run.interaction || typeof run.interaction !== 'object') {
      return { ok: false, error: `Run "${run.run_id}" is missing "interaction" metrics.` };
    }
  }

  const runs = obj.runs as BenchmarkRun[];
  const families: Record<string, string[]> = {};
  for (const r of runs) {
    const fam = r.family || 'other';
    if (!families[fam]) families[fam] = [];
    families[fam].push(r.run_id);
  }

  const summary = {
    num_runs: runs.length,
    total_rows: runs.reduce((acc, r) => acc + (r.total_rows || 0), 0),
    valid_rows: runs.reduce((acc, r) => acc + (r.valid_rows || 0), 0),
    rejected_rows: runs.reduce((acc, r) => acc + (r.rejected_rows || 0), 0),
    families,
  };

  return {
    ok: true,
    data: {
      schema_version: typeof obj.schema_version === 'string' ? obj.schema_version : '1.0',
      generated_at: typeof obj.generated_at === 'string' ? obj.generated_at : new Date().toISOString(),
      run_dir: typeof obj.run_dir === 'string' ? obj.run_dir : 'uploaded',
      summary,
      runs,
    },
  };
}

export function formatMs(val: number | null | undefined, digits = 3): string {
  if (val === null || val === undefined || !Number.isFinite(val)) return 'N/A';
  return val.toFixed(digits);
}

export function formatUs(msOrUs: number | null | undefined, digits = 1, isAlreadyUs = false): string {
  if (msOrUs === null || msOrUs === undefined || !Number.isFinite(msOrUs)) return 'N/A';
  const v = isAlreadyUs ? msOrUs : msOrUs * 1000;
  return v.toFixed(digits);
}

export function formatSignedPct(val: number | null | undefined, digits = 2): string {
  if (val === null || val === undefined || !Number.isFinite(val)) return 'N/A';
  if (Math.abs(val) < 1e-9) return '0.00%';
  return `${val > 0 ? '+' : ''}${val.toFixed(digits)}%`;
}

export function formatLatencyAuto(ms: number | null | undefined): { value: string; unit: 'ms' | 'µs' } {
  if (ms === null || ms === undefined || !Number.isFinite(ms)) {
    return { value: 'N/A', unit: 'ms' };
  }
  if (Math.abs(ms) < 0.5) {
    return { value: (ms * 1000).toFixed(1), unit: 'µs' };
  }
  return { value: ms.toFixed(3), unit: 'ms' };
}

export function formatRegimeLabel(regime: InteractionRegime): string {
  switch (regime) {
    case 'super_additive':
      return 'Super-additive';
    case 'near_additive':
      return 'Near-additive';
    case 'sub_additive':
      return 'Sub-additive';
    default:
      return 'Insufficient data';
  }
}

export function formatRunTitle(run: BenchmarkRun): string {
  const m = run.metadata;
  if (run.family === 'synthetic_main') {
    return `Main Synthetic · ${m.rounds ?? '?'}r · seed ${m.seed ?? '?'}`;
  }
  if (run.family === 'write_pressure') {
    return `Write Pressure ${m.write_percent ?? '?'}% · ${m.rounds ?? '?'}r · seed ${m.seed ?? '?'}`;
  }
  if (run.family === 'embedding_headstart') {
    return `Embedding Bag · ${m.requested_fg_delay_us ?? 0} µs delay · seed ${m.seed ?? '?'}`;
  }
  if (run.family === 'embedding_bag') {
    return `Embedding Bag · data ${m.data_seed ?? '?'} · seed ${m.seed ?? '?'}`;
  }
  if (run.family === 'synthetic_fgsweep') {
    return `FG Sweep ${m.fg_kb ?? '?'} KiB · seed ${m.seed ?? '?'}`;
  }
  if (run.family === 'synthetic_reuse') {
    return `BG Reuse ${m.bg_mb ?? '?'} MiB × ${m.bg_passes ?? '?'}p`;
  }
  return run.run_id;
}

export function pickPrimaryRun(runs: BenchmarkRun[]): BenchmarkRun {
  return (
    runs.find((r) => r.family === 'synthetic_main' && r.metadata.seed === 42) ||
    runs.find((r) => r.family === 'synthetic_main') ||
    runs[0]
  );
}

export function getAvailableSeeds(runs: BenchmarkRun[]): number[] {
  const set = new Set<number>();
  for (const r of runs) {
    if (typeof r.metadata.seed === 'number') set.add(r.metadata.seed);
  }
  return Array.from(set).sort((a, b) => a - b);
}

export function getWritePressureSeries(runs: BenchmarkRun[], seed: number | null): BenchmarkRun[] {
  const wpRuns = runs.filter(
    (r) =>
      r.family === 'write_pressure' &&
      typeof r.metadata.write_percent === 'number' &&
      (seed === null || r.metadata.seed === seed)
  );
  return [...wpRuns].sort((a, b) => (a.metadata.write_percent ?? 0) - (b.metadata.write_percent ?? 0));
}

export function computeInteractionDecomposition(run: BenchmarkRun) {
  const def = run.policies.DEFAULT.fg_span_p50_ms ?? 0;
  const load = run.policies.LOAD_CS.fg_span_p50_ms ?? 0;
  const store = run.policies.STORE_CS.fg_span_p50_ms ?? 0;
  const both = run.policies.BOTH_CS.fg_span_p50_ms ?? 0;

  const loadSoloSavingUs = (def - load) * 1000;
  const storeSoloSavingUs = (def - store) * 1000;
  const bothTotalSavingUs = (def - both) * 1000;
  const additiveExpectedUs = loadSoloSavingUs + storeSoloSavingUs;
  const extraSynergyUs = bothTotalSavingUs - additiveExpectedUs;
  const unpairedDeltaIntUs = (both - load - store + def) * 1000;

  return {
    defaultMs: def,
    loadMs: load,
    storeMs: store,
    bothMs: both,
    loadSoloSavingUs,
    storeSoloSavingUs,
    bothTotalSavingUs,
    additiveExpectedUs,
    extraSynergyUs,
    unpairedDeltaIntUs,
    pairedDeltaIntUs: run.interaction.delta_int_p50_us ?? unpairedDeltaIntUs,
    pairedDeltaIntPct: run.interaction.delta_int_pct_of_default ?? (def > 0 ? (unpairedDeltaIntUs / (def * 1000)) * 100 : 0),
  };
}

export function computeCarryoverStats(run: BenchmarkRun, policy: 'LOAD_CS' | 'BOTH_CS') {
  const group = run.carryover_by_prev_config?.[policy];
  if (!group) {
    return { entries: [] as Array<{ prevConfig: string; n: number; p50Ms: number; deltaFromOverallPct: number }>, minMs: 0, maxMs: 0, spreadMs: 0, spreadPct: 0 };
  }
  const overall = run.policies[policy].fg_span_p50_ms ?? 1;
  const entries = Object.entries(group)
    .filter(([, v]) => v.fg_span_p50_ms !== null)
    .map(([prevConfig, v]) => {
      const p50Ms = v.fg_span_p50_ms as number;
      return {
        prevConfig,
        n: v.n,
        p50Ms,
        deltaFromOverallPct: overall > 0 ? ((p50Ms - overall) / overall) * 100 : 0,
      };
    })
    .sort((a, b) => a.p50Ms - b.p50Ms);

  if (entries.length === 0) {
    return { entries, minMs: 0, maxMs: 0, spreadMs: 0, spreadPct: 0 };
  }
  const minMs = entries[0].p50Ms;
  const maxMs = entries[entries.length - 1].p50Ms;
  const spreadMs = maxMs - minMs;
  const spreadPct = overall > 0 ? (spreadMs / overall) * 100 : 0;
  return { entries, minMs, maxMs, spreadMs, spreadPct };
}

export function computeBgThroughputDeltaPct(run: BenchmarkRun, policy: PolicyKey): number | null {
  const base = run.policies.DEFAULT.bg_eff_gbps;
  const val = run.policies[policy].bg_eff_gbps;
  if (base === null || val === null || base <= 0) return null;
  return ((val - base) / base) * 100;
}

export function formatShortPrevConfig(cfg: string): string {
  return cfg
    .replace('FG_PLUS_BG_', 'FG+BG ')
    .replace('BG_SOLO_', 'BG ')
    .replace('FG_SOLO', 'FG Solo')
    .replace('_DEFAULT', ' Def')
    .replace('_BOTH_CS', ' Both')
    .replace('_LOAD_CS', ' Load')
    .replace('_STORE_CS', ' Store');
}

export function buildSummaryCsv(runs: BenchmarkRun[]): string {
  const headers = [
    'run_id',
    'family',
    'seed',
    'write_percent',
    'requested_fg_delay_us',
    'policy',
    'n',
    'fg_span_p50_ms',
    'fg_span_p95_ms',
    'fg_span_p99_ms',
    'paired_reduction_p50_pct',
    'paired_saving_p50_us',
    'paired_win_pct',
    'bg_eff_gbps',
    'bg_eff_gbps_solo',
    'overlap_p50_pct',
    'shared_sm_trial_pct',
    'delta_int_p50_us',
    'delta_int_pct_of_default',
    'regime',
  ];
  const lines = [headers.join(',')];
  for (const r of runs) {
    for (const pol of POLICY_KEYS) {
      const p = r.policies[pol];
      lines.push(
        [
          r.run_id,
          r.family,
          r.metadata.seed ?? '',
          r.metadata.write_percent ?? '',
          r.metadata.requested_fg_delay_us ?? '',
          pol,
          p.n,
          p.fg_span_p50_ms ?? '',
          p.fg_span_p95_ms ?? '',
          p.fg_span_p99_ms ?? '',
          p.paired_reduction_p50_pct ?? '',
          p.paired_saving_p50_us ?? '',
          p.paired_win_pct ?? '',
          p.bg_eff_gbps ?? '',
          p.bg_eff_gbps_solo ?? '',
          p.overlap_p50_pct ?? '',
          p.shared_sm_trial_pct ?? '',
          r.interaction.delta_int_p50_us ?? '',
          r.interaction.delta_int_pct_of_default ?? '',
          r.interaction.regime,
        ].join(',')
      );
    }
  }
  return lines.join('\n') + '\n';
}

export function buildVivaBriefText(data: DashboardData): string {
  const main = pickPrimaryRun(data.runs);
  const wpRuns = getWritePressureSeries(data.runs, main.metadata.seed ?? null);
  const hsRuns = data.runs
    .filter((r) => r.family === 'embedding_headstart')
    .sort((a, b) => (a.metadata.requested_fg_delay_us ?? 0) - (b.metadata.requested_fg_delay_us ?? 0));

  const lines = [
    `CacheQoS Empirical Summary (Tesla T4 · sm_75 · 4 MiB L2)`,
    `Dataset: ${data.summary.num_runs} runs, ${data.summary.valid_rows}/${data.summary.total_rows} valid trials (${data.summary.rejected_rows} rejected)`,
    ``,
    `1. Main Synthetic (${main.run_id}):`,
    `   FG_SOLO:  ${formatMs(main.fg_solo.fg_span_p50_ms)} ms (P95 ${formatMs(main.fg_solo.fg_span_p95_ms)})`,
    `   DEFAULT:  ${formatMs(main.policies.DEFAULT.fg_span_p50_ms)} ms | BG ${main.policies.DEFAULT.bg_eff_gbps?.toFixed(2)} GB/s`,
    `   LOAD_CS:  ${formatMs(main.policies.LOAD_CS.fg_span_p50_ms)} ms (-${main.policies.LOAD_CS.paired_reduction_p50_pct?.toFixed(2)}%, ${main.policies.LOAD_CS.paired_win_pct?.toFixed(0)}% win) | BG ${main.policies.LOAD_CS.bg_eff_gbps?.toFixed(2)} GB/s`,
    `   STORE_CS: ${formatMs(main.policies.STORE_CS.fg_span_p50_ms)} ms (-${main.policies.STORE_CS.paired_reduction_p50_pct?.toFixed(2)}%, ${main.policies.STORE_CS.paired_win_pct?.toFixed(0)}% win) | BG ${main.policies.STORE_CS.bg_eff_gbps?.toFixed(2)} GB/s`,
    `   BOTH_CS:  ${formatMs(main.policies.BOTH_CS.fg_span_p50_ms)} ms (-${main.policies.BOTH_CS.paired_reduction_p50_pct?.toFixed(2)}%, ${main.policies.BOTH_CS.paired_win_pct?.toFixed(0)}% win) | BG ${main.policies.BOTH_CS.bg_eff_gbps?.toFixed(2)} GB/s`,
    `   2x2 delta_int: ${main.interaction.delta_int_p50_us?.toFixed(2)} us (${main.interaction.delta_int_pct_of_default?.toFixed(2)}% of DEFAULT, ${main.interaction.regime})`,
  ];

  if (wpRuns.length > 0) {
    lines.push(``, `2. Write-Pressure Interaction Sweep:`);
    for (const r of wpRuns) {
      lines.push(
        `   ${r.metadata.write_percent}% writes (${r.run_id}): LOAD_CS -${r.policies.LOAD_CS.paired_reduction_p50_pct?.toFixed(2)}%, STORE_CS -${r.policies.STORE_CS.paired_reduction_p50_pct?.toFixed(2)}%, BOTH_CS -${r.policies.BOTH_CS.paired_reduction_p50_pct?.toFixed(2)}% | delta_int=${r.interaction.delta_int_p50_us?.toFixed(1)} us (${r.interaction.regime})`
      );
    }
  }

  if (hsRuns.length > 0) {
    lines.push(``, `3. Embedding-Bag Head-Start Control:`);
    for (const r of hsRuns) {
      lines.push(
        `   delay=${r.metadata.requested_fg_delay_us} us (${r.run_id}): LOAD_CS -${r.policies.LOAD_CS.paired_reduction_p50_pct?.toFixed(2)}% (${r.policies.LOAD_CS.paired_win_pct?.toFixed(0)}% win) | BOTH_CS -${r.policies.BOTH_CS.paired_reduction_p50_pct?.toFixed(2)}% (${r.policies.BOTH_CS.paired_win_pct?.toFixed(0)}% win) | delta_int=${r.interaction.delta_int_p50_us?.toFixed(2)} us`
      );
    }
  }

  lines.push(
    ``,
    `Caveats: PTX .cs/.ca/.wb are eviction hints, not guaranteed hardware isolation. bg_eff_gbps reports logical read + bulk-write bytes/sec, not DRAM counter bandwidth.`
  );
  return lines.join('\n');
}
