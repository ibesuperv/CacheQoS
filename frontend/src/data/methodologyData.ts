export interface IsaLoweringRow {
  role: string;
  ptx: string;
  sass: string;
  behavior: string;
  scope: string;
}

export interface SourceAuditEntry {
  file: string;
  binary: string;
  sha256: string;
  purpose: string;
  highlightCode: string;
}

export const ISA_LOWERING_TABLE: IsaLoweringRow[] = [
  {
    role: 'Foreground Load',
    ptx: 'ld.global.cg.{u32,f32}',
    sass: 'LDG.E.STRONG.GPU',
    behavior: 'Bypass L1, cache in shared L2',
    scope: 'GPU L2',
  },
  {
    role: 'BG Default Load',
    ptx: 'ld.global.ca.u32',
    sass: 'LDG.E.STRONG.CTA',
    behavior: 'Normal cache-allocate policy (evicts FG)',
    scope: 'L1 / L2',
  },
  {
    role: 'BG Default Store',
    ptx: 'st.global.wb.u32',
    sass: 'STG.E.STRONG.CTA',
    behavior: 'Write-back allocate in L2 (dirty lines)',
    scope: 'L2',
  },
  {
    role: 'BG Evict-First Load',
    ptx: 'ld.global.cs.u32',
    sass: 'LDG.E.EF.SYS',
    behavior: 'Streaming evict-first hint on read',
    scope: 'SYS / L2 EF',
  },
  {
    role: 'BG Evict-First Store',
    ptx: 'st.global.cs.u32',
    sass: 'STG.E.EF.SYS',
    behavior: 'Streaming evict-first hint on write',
    scope: 'SYS / L2 EF',
  },
];

export const SOURCE_AUDIT_REGISTRY: SourceAuditEntry[] = [
  {
    file: 'src/stage4_experiments.cu',
    binary: 'stage4_experiments',
    sha256: 'd893bc17bc1aaac99f254eb7fdcf5ecccdadb9d924af6053935100596b594bdc',
    purpose: 'Core 2×2 factorial synthetic benchmark (FG 2 MiB L2-hot reads vs BG 64 MiB stream) with per-block %globaltimer and %smid overlap tracking.',
    highlightCode: `template <bool LoadCs>
__device__ __forceinline__ uint32_t bg_load_u32(const uint32_t* ptr) {
  uint32_t val;
  if constexpr (LoadCs) {
    asm volatile("ld.global.cs.u32 %0, [%1];" : "=r"(val) : "l"(ptr) : "memory");
  } else {
    asm volatile("ld.global.ca.u32 %0, [%1];" : "=r"(val) : "l"(ptr) : "memory");
  }
  return val;
}`,
  },
  {
    file: 'src/research_write_pressure.cu',
    binary: 'research_write_pressure',
    sha256: 'ac2c752d9fc7c038c61f230f93bf9db0f734c740bf67abc4d36ed32fa493105e',
    purpose: 'Diagnostic sweep controlling BG bulk-write ratio (0%, 25%, 100%) using warp-uniform predicates and 0xDEADBEEF sentinel checks.',
    highlightCode: `if constexpr (WritePercent == 100) {
  bg_store_u32<StoreCs>(out + i, out_val);
} else if constexpr (WritePercent == 25) {
  // Warp-uniform: identical across all 32 lanes of every warp.
  if (((i >> 5) & 3ULL) == 0ULL) {
    bg_store_u32<StoreCs>(out + i, out_val);
  }
}`,
  },
  {
    file: 'src/research_embedding_bag.cu',
    binary: 'research_embedding_bag',
    sha256: 'cefb367bcd2de6a792c35bd2f9b296cdb9c2e54e070e9156fc1dead8be3d8a0a',
    purpose: 'Real ML application validation: warp-per-bag FP32 Embedding-Bag sum (4096×128 = 2 MiB table, 1024 bags × 64 entries) with exact CPU integer reference.',
    highlightCode: `for (size_t k = 0; k < bag_size; ++k) {
  uint32_t row = indices[idx_base + k];
  const float* row_ptr = table + static_cast<size_t>(row) * 128ULL;
  acc0 += fg_load_cg_f32(row_ptr + lane);
  acc1 += fg_load_cg_f32(row_ptr + lane + 32ULL);
  acc2 += fg_load_cg_f32(row_ptr + lane + 64ULL);
  acc3 += fg_load_cg_f32(row_ptr + lane + 96ULL);
}`,
  },
  {
    file: 'src/research_embedding_headstart.cu',
    binary: 'research_embedding_headstart',
    sha256: '8da623c1f745b4188954fa99b6ee2c2b316c80c9f29b749b88404241901ff554',
    purpose: 'Controlled BG head-start probe (0 µs vs 1000 µs GPU-side delay kernel excluded from FG timing events) measuring actual head-start in microseconds.',
    highlightCode: `__global__ void fg_delay_kernel(unsigned long long delay_ns) {
  if (delay_ns == 0ULL) return;
  unsigned long long t0 = read_globaltimer_ns();
  while ((read_globaltimer_ns() - t0) < delay_ns) {
  }
}`,
  },
];

export const VIVA_TOUR_STEPS = [
  {
    id: 'main-win',
    tab: 'overview' as const,
    label: '1. Main Finding',
    headline: 'Combining load and store evict-first hints cuts FG latency by 35.9% with zero BG slowdown.',
    note: 'On Tesla T4 (4 MiB L2), BOTH_CS wins 100% of paired rounds (4.128 → 2.654 ms) while background logical throughput actually rises +8.3% (96.6 → 104.6 GB/s).',
  },
  {
    id: 'write-pressure',
    tab: 'write-pressure' as const,
    label: '2. Why Super-Additive?',
    headline: 'STORE_CS alone is ineffective (~0%). Its synergy activates monotonically with write pressure.',
    note: 'At 0% writes, Δ_int is -6.5 µs (near-additive). At 25% writes it jumps to -259.1 µs (-7.2%), and at 100% writes to -777.0 µs (-18.9%). Once loads stop flooding L2, dirty stores become the bottleneck.',
  },
  {
    id: 'headstart',
    tab: 'embedding-bag' as const,
    label: '3. Real ML Workload',
    headline: 'When BG gets a 1 ms head-start, LOAD_CS collapses to noise — BOTH_CS holds steady.',
    note: 'In the FP32 Embedding-Bag kernel, a 1000 µs BG head-start drops LOAD_CS from -4.54% (92% win) to -0.38% (52% win). BOTH_CS retains its full -8.81% win at 100% win rate.',
  },
  {
    id: 'rigor',
    tab: 'diagnostics' as const,
    label: '4. Methodological Rigor',
    headline: 'Randomized trial ordering neutralizes up to 26% L2 carryover bias on LOAD_CS.',
    note: 'LOAD_CS P50 swings 0.85 ms depending on the preceding trial, while BOTH_CS stays stable. Every run records 100% overlap, 0% shared SMs, 0 rejected intervals, and audited sm_75 SASS.',
  },
];
