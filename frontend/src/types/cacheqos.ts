export type PolicyKey = 'DEFAULT' | 'LOAD_CS' | 'STORE_CS' | 'BOTH_CS';
export type SeriesKey = 'FG_SOLO' | PolicyKey;

export type RunFamily =
  | 'synthetic_main'
  | 'synthetic_fgsweep'
  | 'synthetic_reuse'
  | 'write_pressure'
  | 'embedding_bag'
  | 'embedding_headstart'
  | 'other';

export type InteractionRegime =
  | 'super_additive'
  | 'near_additive'
  | 'sub_additive'
  | 'insufficient_data';

export interface RunMetadata {
  gpu_name?: string;
  compute_capability?: string;
  sm_count?: number;
  l2_cache_bytes?: number;
  cuda_runtime_version?: number;
  cuda_driver_version?: number;
  nvcc_version?: string;
  source_sha256?: string;
  rounds?: number;
  warmup?: number;
  seed?: number;
  data_seed?: number;
  fg_workload?: string;
  num_rows?: number;
  emb_dim?: number;
  num_bags?: number;
  bag_size?: number;
  fg_table_bytes?: number;
  fg_indices_bytes?: number;
  fg_output_bytes?: number;
  fg_logical_table_read_bytes_per_batch?: number;
  fg_kb?: number;
  fg_passes?: number;
  fg_blocks?: number;
  bg_mb?: number;
  bg_passes?: number;
  bg_blocks?: number;
  threads?: number;
  write_percent?: number;
  requested_fg_delay_us?: number;
  bg_logical_read_bytes_per_trial?: number;
  bg_logical_bulk_write_bytes_per_trial?: number;
  bg_checksum_store_bytes_per_trial?: number;
  partial_overlap_threshold_pct?: number;
  rejected_trials?: number;
  csv_path?: string;
}

export interface FgSoloMetrics {
  n: number;
  fg_span_p50_ms: number | null;
  fg_span_p95_ms: number | null;
  fg_span_p99_ms: number | null;
  fg_event_p50_ms: number | null;
  fg_event_p95_ms: number | null;
}

export interface PolicyMetrics {
  n: number;
  fg_span_p50_ms: number | null;
  fg_span_p95_ms: number | null;
  fg_span_p99_ms: number | null;
  fg_event_p50_ms: number | null;
  fg_event_p95_ms: number | null;
  paired_n: number;
  paired_reduction_p50_pct: number | null;
  paired_saving_p50_us: number | null;
  paired_win_pct: number | null;
  unpaired_p50_reduction_pct: number | null;
  bg_eff_gbps: number | null;
  bg_eff_gbps_solo: number | null;
  bg_eff_gbps_trial_p50: number | null;
  overlap_min_pct: number | null;
  overlap_p50_pct: number | null;
  partial_overlap_trial_pct: number | null;
  shared_sm_trial_pct: number | null;
  headstart_us_min: number | null;
  headstart_us_p50: number | null;
  headstart_us_max: number | null;
}

export interface InteractionMetrics {
  formula: string;
  paired_n: number;
  delta_int_p50_ms: number | null;
  delta_int_p50_us: number | null;
  delta_int_p05_us: number | null;
  delta_int_p95_us: number | null;
  delta_int_pct_of_default: number | null;
  regime: InteractionRegime;
}

export interface CarryoverEntry {
  n: number;
  fg_span_p50_ms: number | null;
}

export interface BenchmarkRun {
  run_id: string;
  csv_file: string;
  meta_file: string | null;
  family: RunFamily;
  bg_gbps_source_column: string | null;
  total_rows: number;
  valid_rows: number;
  rejected_rows: number;
  metadata: RunMetadata;
  fg_solo: FgSoloMetrics;
  policies: Record<PolicyKey, PolicyMetrics>;
  interaction: InteractionMetrics;
  carryover_by_prev_config: Partial<Record<'LOAD_CS' | 'BOTH_CS', Record<string, CarryoverEntry>>>;
}

export interface DashboardSummary {
  num_runs: number;
  total_rows: number;
  valid_rows: number;
  rejected_rows: number;
  families: Record<string, string[]>;
}

export interface DashboardData {
  schema_version: string;
  generated_at: string;
  run_dir: string;
  summary: DashboardSummary;
  runs: BenchmarkRun[];
}

export type AppTab =
  | 'overview'
  | 'write-pressure'
  | 'embedding-bag'
  | 'diagnostics'
  | 'methodology';
