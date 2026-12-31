#include <cuda_runtime.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <numeric>
#include <random>
#include <set>
#include <string>
#include <utility>
#include <vector>

#define CUDA_CHECK(call)                                                     \
  do {                                                                       \
    cudaError_t err__ = (call);                                              \
    if (err__ != cudaSuccess) {                                              \
      std::fprintf(stderr,                                                   \
                   "[CUDA ERROR] %s:%d | call: %s | %s (%d): %s\n",          \
                   __FILE__, __LINE__, #call, cudaGetErrorName(err__),       \
                   static_cast<int>(err__), cudaGetErrorString(err__));      \
      std::exit(EXIT_FAILURE);                                               \
    }                                                                        \
  } while (0)

struct Config {
  int rounds = 5;
  int warmup = 20;
  uint32_t seed = 42;
  uint32_t data_seed = 1337;
  size_t num_rows = 4096;
  size_t emb_dim = 128;
  size_t num_bags = 1024;
  size_t bag_size = 64;
  int fg_blocks = 16;
  size_t bg_mb = 64;
  int bg_passes = 32;
  int bg_blocks = 24;
  int threads = 256;
  int write_percent = 100;
  int fg_delay_us = 0;
  std::string csv_path = "research_embedding_headstart.csv";
  std::string meta_path = "";
  std::string src_hash = "";
  std::string nvcc_ver = "";
  double partial_ov_thresh = 95.0;
};

struct BlockTiming {
  unsigned long long start_ns;
  unsigned long long end_ns;
  unsigned int smid;
  unsigned int pad;
};

__device__ __forceinline__ unsigned long long read_globaltimer_ns() {
  unsigned long long t;
  asm volatile("mov.u64 %0, %%globaltimer;" : "=l"(t));
  return t;
}

__device__ __forceinline__ unsigned int read_smid() {
  unsigned int id;
  asm volatile("mov.u32 %0, %%smid;" : "=r"(id));
  return id;
}

// Foreground embedding-table load: explicit ld.global.cg.f32 (L1 bypass, L2 cached).
__device__ __forceinline__ float fg_load_cg_f32(const float* ptr) {
  float val;
  asm volatile("ld.global.cg.f32 %0, [%1];" : "=f"(val) : "l"(ptr) : "memory");
  return val;
}

// Explicit background load/store cache policies (4 compile-time combinations).
template <bool LoadCs>
__device__ __forceinline__ uint32_t bg_load_u32(const uint32_t* ptr) {
  uint32_t val;
  if constexpr (LoadCs) {
    asm volatile("ld.global.cs.u32 %0, [%1];" : "=r"(val) : "l"(ptr) : "memory");
  } else {
    asm volatile("ld.global.ca.u32 %0, [%1];" : "=r"(val) : "l"(ptr) : "memory");
  }
  return val;
}

template <bool StoreCs>
__device__ __forceinline__ void bg_store_u32(uint32_t* ptr, uint32_t val) {
  if constexpr (StoreCs) {
    asm volatile("st.global.cs.u32 [%0], %1;" :: "l"(ptr), "r"(val) : "memory");
  } else {
    asm volatile("st.global.wb.u32 [%0], %1;" :: "l"(ptr), "r"(val) : "memory");
  }
}

constexpr uint32_t kBgSentinel = 0xDEADBEEFu;

__global__ void init_bg_kernel(uint32_t* bg_in, uint32_t* bg_out, size_t n) {
  size_t tid = static_cast<size_t>(blockIdx.x) * blockDim.x + threadIdx.x;
  size_t stride = static_cast<size_t>(gridDim.x) * blockDim.x;
  for (size_t i = tid; i < n; i += stride) {
    bg_in[i] = static_cast<uint32_t>((i * 17ULL + 3ULL) & 0xFFFFULL);
    bg_out[i] = kBgSentinel;
  }
}

__global__ void fill_sentinel_kernel(uint32_t* bg_out, size_t n) {
  size_t tid = static_cast<size_t>(blockIdx.x) * blockDim.x + threadIdx.x;
  size_t stride = static_cast<size_t>(gridDim.x) * blockDim.x;
  for (size_t i = tid; i < n; i += stride) {
    bg_out[i] = kBgSentinel;
  }
}

__global__ void fg_delay_kernel(unsigned long long delay_ns) {
  if (delay_ns == 0ULL) return;
  unsigned long long t0 = read_globaltimer_ns();
  while ((read_globaltimer_ns() - t0) < delay_ns) {
  }
}

constexpr float kFgSentinel = -9999.5f;

__global__ void fill_fg_sentinel_kernel(float* out, size_t n) {
  size_t tid = static_cast<size_t>(blockIdx.x) * blockDim.x + threadIdx.x;
  size_t stride = static_cast<size_t>(gridDim.x) * blockDim.x;
  for (size_t i = tid; i < n; i += stride) {
    out[i] = kFgSentinel;
  }
}

__global__ void fg_prime_table_kernel(const float* __restrict__ table,
                                      float* __restrict__ sink,
                                      size_t table_elems) {
  size_t tid = static_cast<size_t>(blockIdx.x) * blockDim.x + threadIdx.x;
  size_t stride = static_cast<size_t>(gridDim.x) * blockDim.x;
  float acc = 0.0f;
  for (size_t i = tid; i < table_elems; i += stride) {
    acc += fg_load_cg_f32(table + i);
  }
  sink[tid] = acc;
}

// Warp-per-bag embedding-bag sum (128 dims = 4 dims/lane across 32 warp lanes).
// Each bag is processed once (no artificial pass loop); barriers only at block entry/exit.
__global__ void fg_embedding_bag_kernel(const float* __restrict__ table,
                                        const uint32_t* __restrict__ indices,
                                        float* __restrict__ out,
                                        size_t num_bags,
                                        size_t bag_size,
                                        BlockTiming* __restrict__ timings) {
  if (threadIdx.x == 0) {
    timings[blockIdx.x].start_ns = read_globaltimer_ns();
    timings[blockIdx.x].smid = read_smid();
  }
  __syncthreads();

  const size_t warps_per_block = static_cast<size_t>(blockDim.x) >> 5;
  const size_t warp_in_block = static_cast<size_t>(threadIdx.x) >> 5;
  const size_t lane = static_cast<size_t>(threadIdx.x) & 31ULL;
  const size_t global_warp = static_cast<size_t>(blockIdx.x) * warps_per_block + warp_in_block;
  const size_t total_warps = static_cast<size_t>(gridDim.x) * warps_per_block;

  for (size_t bag = global_warp; bag < num_bags; bag += total_warps) {
    float acc0 = 0.0f;
    float acc1 = 0.0f;
    float acc2 = 0.0f;
    float acc3 = 0.0f;

    const size_t idx_base = bag * bag_size;
    for (size_t k = 0; k < bag_size; ++k) {
      uint32_t row = indices[idx_base + k];
      const float* row_ptr = table + static_cast<size_t>(row) * 128ULL;
      acc0 += fg_load_cg_f32(row_ptr + lane);
      acc1 += fg_load_cg_f32(row_ptr + lane + 32ULL);
      acc2 += fg_load_cg_f32(row_ptr + lane + 64ULL);
      acc3 += fg_load_cg_f32(row_ptr + lane + 96ULL);
    }

    float* out_ptr = out + bag * 128ULL;
    out_ptr[lane] = acc0;
    out_ptr[lane + 32ULL] = acc1;
    out_ptr[lane + 64ULL] = acc2;
    out_ptr[lane + 96ULL] = acc3;
  }

  __syncthreads();
  if (threadIdx.x == 0) {
    timings[blockIdx.x].end_ns = read_globaltimer_ns();
  }
}

template <bool LoadCs, bool StoreCs, int WritePercent>
__global__ void bg_stream_kernel(const uint32_t* __restrict__ in,
                                 uint32_t* __restrict__ out,
                                 uint32_t* __restrict__ checksum_out,
                                 size_t n_elems,
                                 int passes,
                                 BlockTiming* __restrict__ timings) {
  static_assert(WritePercent == 0 || WritePercent == 25 || WritePercent == 100,
                "WritePercent must be 0, 25, or 100");
  if (threadIdx.x == 0) {
    timings[blockIdx.x].start_ns = read_globaltimer_ns();
    timings[blockIdx.x].smid = read_smid();
  }
  __syncthreads();

  size_t tid = static_cast<size_t>(blockIdx.x) * blockDim.x + threadIdx.x;
  size_t stride = static_cast<size_t>(gridDim.x) * blockDim.x;

  uint32_t acc = 0u;
  for (int p = 0; p < passes; ++p) {
    uint32_t delta = static_cast<uint32_t>(p + 1);
    for (size_t i = tid; i < n_elems; i += stride) {
      uint32_t v = bg_load_u32<LoadCs>(in + i);
      uint32_t out_val = v + delta;
      acc += out_val;
      if constexpr (WritePercent == 100) {
        bg_store_u32<StoreCs>(out + i, out_val);
      } else if constexpr (WritePercent == 25) {
        // Warp-uniform: tid starts 32-aligned and stride is a multiple of 32,
        // so (i >> 5) & 3 is identical across all 32 lanes of every warp.
        if (((i >> 5) & 3ULL) == 0ULL) {
          bg_store_u32<StoreCs>(out + i, out_val);
        }
      }
    }
  }
  // Small per-thread checksum store (distinct from bulk output writes).
  checksum_out[tid] = acc;

  __syncthreads();
  if (threadIdx.x == 0) {
    timings[blockIdx.x].end_ns = read_globaltimer_ns();
  }
}

enum class BgPolicy { NONE, DEFAULT, LOAD_CS, STORE_CS, BOTH_CS };

enum class Mode {
  FG_SOLO,
  BG_SOLO_DEFAULT,
  BG_SOLO_LOAD_CS,
  BG_SOLO_STORE_CS,
  BG_SOLO_BOTH_CS,
  FG_PLUS_BG_DEFAULT,
  FG_PLUS_BG_LOAD_CS,
  FG_PLUS_BG_STORE_CS,
  FG_PLUS_BG_BOTH_CS
};

static bool mode_has_fg(Mode m) {
  return m == Mode::FG_SOLO || m == Mode::FG_PLUS_BG_DEFAULT ||
         m == Mode::FG_PLUS_BG_LOAD_CS || m == Mode::FG_PLUS_BG_STORE_CS ||
         m == Mode::FG_PLUS_BG_BOTH_CS;
}

static bool mode_has_bg(Mode m) { return m != Mode::FG_SOLO; }

static BgPolicy mode_policy(Mode m) {
  switch (m) {
    case Mode::FG_SOLO: return BgPolicy::NONE;
    case Mode::BG_SOLO_DEFAULT:
    case Mode::FG_PLUS_BG_DEFAULT: return BgPolicy::DEFAULT;
    case Mode::BG_SOLO_LOAD_CS:
    case Mode::FG_PLUS_BG_LOAD_CS: return BgPolicy::LOAD_CS;
    case Mode::BG_SOLO_STORE_CS:
    case Mode::FG_PLUS_BG_STORE_CS: return BgPolicy::STORE_CS;
    case Mode::BG_SOLO_BOTH_CS:
    case Mode::FG_PLUS_BG_BOTH_CS: return BgPolicy::BOTH_CS;
  }
  return BgPolicy::NONE;
}

static const char* mode_name(Mode m) {
  switch (m) {
    case Mode::FG_SOLO: return "FG_SOLO";
    case Mode::BG_SOLO_DEFAULT: return "BG_SOLO_DEFAULT";
    case Mode::BG_SOLO_LOAD_CS: return "BG_SOLO_LOAD_CS";
    case Mode::BG_SOLO_STORE_CS: return "BG_SOLO_STORE_CS";
    case Mode::BG_SOLO_BOTH_CS: return "BG_SOLO_BOTH_CS";
    case Mode::FG_PLUS_BG_DEFAULT: return "FG_PLUS_BG_DEFAULT";
    case Mode::FG_PLUS_BG_LOAD_CS: return "FG_PLUS_BG_LOAD_CS";
    case Mode::FG_PLUS_BG_STORE_CS: return "FG_PLUS_BG_STORE_CS";
    case Mode::FG_PLUS_BG_BOTH_CS: return "FG_PLUS_BG_BOTH_CS";
  }
  return "UNKNOWN";
}

static const char* policy_name(Mode m) {
  switch (mode_policy(m)) {
    case BgPolicy::NONE: return "NONE";
    case BgPolicy::DEFAULT: return "DEFAULT";
    case BgPolicy::LOAD_CS: return "LOAD_CS";
    case BgPolicy::STORE_CS: return "STORE_CS";
    case BgPolicy::BOTH_CS: return "BOTH_CS";
  }
  return "UNKNOWN";
}

using Interval = std::pair<uint64_t, uint64_t>;

struct UnionSummary {
  bool valid = false;
  std::vector<Interval> intervals;
  uint64_t min_start_ns = 0;
  uint64_t union_ns = 0;
  uint64_t span_ns = 0;
  std::set<unsigned int> sms;
};

static UnionSummary build_union(const std::vector<BlockTiming>& blocks) {
  UnionSummary out;
  if (blocks.empty()) return out;

  std::vector<Interval> raw;
  raw.reserve(blocks.size());
  uint64_t min_s = UINT64_MAX;
  uint64_t max_e = 0;

  for (const auto& b : blocks) {
    if (b.start_ns == 0 || b.end_ns <= b.start_ns) {
      out.valid = false;
      return out;
    }
    raw.emplace_back(static_cast<uint64_t>(b.start_ns),
                     static_cast<uint64_t>(b.end_ns));
    min_s = std::min(min_s, static_cast<uint64_t>(b.start_ns));
    max_e = std::max(max_e, static_cast<uint64_t>(b.end_ns));
    out.sms.insert(b.smid);
  }

  std::sort(raw.begin(), raw.end());
  for (const auto& iv : raw) {
    if (out.intervals.empty() || iv.first > out.intervals.back().second) {
      out.intervals.push_back(iv);
    } else {
      out.intervals.back().second = std::max(out.intervals.back().second, iv.second);
    }
  }

  for (const auto& iv : out.intervals) {
    out.union_ns += (iv.second - iv.first);
  }
  out.min_start_ns = min_s;
  out.span_ns = max_e - min_s;
  out.valid = (out.union_ns > 0 && out.span_ns > 0);
  return out;
}

static uint64_t intersect_unions_ns(const std::vector<Interval>& a,
                                    const std::vector<Interval>& b) {
  uint64_t total = 0;
  size_t i = 0, j = 0;
  while (i < a.size() && j < b.size()) {
    uint64_t lo = std::max(a[i].first, b[j].first);
    uint64_t hi = std::min(a[i].second, b[j].second);
    if (hi > lo) total += (hi - lo);
    if (a[i].second < b[j].second) ++i;
    else ++j;
  }
  return total;
}

static size_t count_shared_sms(const std::set<unsigned int>& a,
                               const std::set<unsigned int>& b) {
  size_t c = 0;
  for (unsigned int sm : a) {
    if (b.count(sm)) ++c;
  }
  return c;
}

struct TrialRow {
  int round = 0;
  int exec_order = 0;
  Mode mode = Mode::FG_SOLO;
  double fg_event_ms = 0.0;
  double fg_gpu_span_ms = 0.0;
  double fg_union_ms = 0.0;
  double bg_event_ms = 0.0;
  double bg_gpu_span_ms = 0.0;
  double bg_eff_rw_gbps = 0.0;
  double block_overlap_ms = 0.0;
  double block_overlap_pct_of_fg = 0.0;
  size_t fg_unique_sms = 0;
  size_t bg_unique_sms = 0;
  size_t shared_sms = 0;
  bool has_headstart = false;
  double actual_bg_headstart_us = 0.0;
  bool partial_overlap = false;
  bool valid_intervals = true;
};

static double percentile(std::vector<double> vals, double p) {
  if (vals.empty()) return 0.0;
  std::sort(vals.begin(), vals.end());
  double idx = (p / 100.0) * static_cast<double>(vals.size() - 1);
  size_t lo = static_cast<size_t>(std::floor(idx));
  size_t hi = static_cast<size_t>(std::ceil(idx));
  double frac = idx - static_cast<double>(lo);
  return vals[lo] * (1.0 - frac) + vals[hi] * frac;
}

static void print_lat_summary(const char* label, const std::vector<double>& v, double solo_p50 = 0.0) {
  if (v.empty()) {
    std::printf("%-26s | (no valid samples)\n", label);
    return;
  }
  double p50 = percentile(v, 50.0);
  double p95 = percentile(v, 95.0);
  double p99 = percentile(v, 99.0);
  if (solo_p50 > 0.0) {
    std::printf("%-26s | n=%4zu | p50=%7.3f (%4.2fx) | p95=%7.3f | p99=%7.3f ms\n",
                label, v.size(), p50, p50 / solo_p50, p95, p99);
  } else {
    std::printf("%-26s | n=%4zu | p50=%7.3f        | p95=%7.3f | p99=%7.3f ms\n",
                label, v.size(), p50, p95, p99);
  }
}

static Config parse_args(int argc, char** argv) {
  Config cfg;
  for (int i = 1; i < argc; ++i) {
    std::string a = argv[i];
    auto next_val = [&](const char* name) -> std::string {
      if (i + 1 >= argc) {
        std::fprintf(stderr, "Missing value for %s\n", name);
        std::exit(EXIT_FAILURE);
      }
      return argv[++i];
    };
    if (a == "--rounds") cfg.rounds = std::stoi(next_val("--rounds"));
    else if (a == "--warmup") cfg.warmup = std::stoi(next_val("--warmup"));
    else if (a == "--seed") cfg.seed = static_cast<uint32_t>(std::stoul(next_val("--seed")));
    else if (a == "--data-seed") cfg.data_seed = static_cast<uint32_t>(std::stoul(next_val("--data-seed")));
    else if (a == "--num-rows") cfg.num_rows = std::stoull(next_val("--num-rows"));
    else if (a == "--emb-dim") cfg.emb_dim = std::stoull(next_val("--emb-dim"));
    else if (a == "--num-bags") cfg.num_bags = std::stoull(next_val("--num-bags"));
    else if (a == "--bag-size") cfg.bag_size = std::stoull(next_val("--bag-size"));
    else if (a == "--fg-delay-us") cfg.fg_delay_us = std::stoi(next_val("--fg-delay-us"));
    else if (a == "--fg-blocks") cfg.fg_blocks = std::stoi(next_val("--fg-blocks"));
    else if (a == "--bg-mb") cfg.bg_mb = std::stoull(next_val("--bg-mb"));
    else if (a == "--bg-passes") cfg.bg_passes = std::stoi(next_val("--bg-passes"));
    else if (a == "--bg-blocks") cfg.bg_blocks = std::stoi(next_val("--bg-blocks"));
    else if (a == "--threads") cfg.threads = std::stoi(next_val("--threads"));
    else if (a == "--write-percent") cfg.write_percent = std::stoi(next_val("--write-percent"));
    else if (a == "--csv") cfg.csv_path = next_val("--csv");
    else if (a == "--meta") cfg.meta_path = next_val("--meta");
    else if (a == "--src-hash") cfg.src_hash = next_val("--src-hash");
    else if (a == "--nvcc-ver") cfg.nvcc_ver = next_val("--nvcc-ver");
    else if (a == "--partial-ov-thresh") cfg.partial_ov_thresh = std::stod(next_val("--partial-ov-thresh"));
    else {
      std::fprintf(stderr, "Unknown argument: %s\n", a.c_str());
      std::exit(EXIT_FAILURE);
    }
  }
  if (cfg.write_percent != 100) {
    std::fprintf(stderr, "[ERROR] Embedding-bag validation fixes BG to --write-percent 100 (got %d)\n", cfg.write_percent);
    std::exit(EXIT_FAILURE);
  }
  if (cfg.emb_dim != 128) {
    std::fprintf(stderr, "[ERROR] Kernel requires --emb-dim 128 (4 dims/lane across 32 lanes)\n");
    std::exit(EXIT_FAILURE);
  }
  if (cfg.fg_delay_us != 0 && cfg.fg_delay_us != 1000) {
    std::fprintf(stderr, "[ERROR] --fg-delay-us must be 0 or 1000 (got %d)\n", cfg.fg_delay_us);
    std::exit(EXIT_FAILURE);
  }
  if (cfg.threads % 32 != 0) {
    std::fprintf(stderr, "[ERROR] --threads must be a multiple of 32 for warp-uniform segments\n");
    std::exit(EXIT_FAILURE);
  }
  return cfg;
}

int main(int argc, char** argv) {
  Config cfg = parse_args(argc, argv);

  CUDA_CHECK(cudaSetDevice(0));
  cudaDeviceProp prop{};
  CUDA_CHECK(cudaGetDeviceProperties(&prop, 0));

  const size_t fg_table_elems = cfg.num_rows * cfg.emb_dim;
  const size_t fg_table_bytes = fg_table_elems * sizeof(float);
  const size_t fg_indices_elems = cfg.num_bags * cfg.bag_size;
  const size_t fg_indices_bytes = fg_indices_elems * sizeof(uint32_t);
  const size_t fg_out_elems = cfg.num_bags * cfg.emb_dim;
  const size_t fg_out_bytes = fg_out_elems * sizeof(float);
  const size_t fg_logical_table_read_bytes = cfg.num_bags * cfg.bag_size * cfg.emb_dim * sizeof(float);

  const size_t bg_bytes = cfg.bg_mb * 1024ULL * 1024ULL;
  const size_t bg_elems = bg_bytes / sizeof(uint32_t);
  if (bg_elems % 128ULL != 0ULL) {
    std::fprintf(stderr, "[ERROR] bg_elems must be a multiple of 128\n");
    return EXIT_FAILURE;
  }
  const size_t fg_total_threads = static_cast<size_t>(cfg.fg_blocks) * cfg.threads;
  const size_t bg_total_threads = static_cast<size_t>(cfg.bg_blocks) * cfg.threads;
  const double bg_read_bytes = static_cast<double>(bg_bytes) * cfg.bg_passes;
  const double bg_bulk_write_bytes = static_cast<double>(bg_bytes) * cfg.bg_passes;
  const double bg_eff_rw_bytes = bg_read_bytes + bg_bulk_write_bytes;
  const size_t bg_checksum_bytes = bg_total_threads * sizeof(uint32_t);

  std::printf("=== CacheQoS Application-Kernel Validation: Embedding-Bag Sum ===\n");
  std::printf("GPU: %s (SMs=%d, L2=%.2f MiB)\n",
              prop.name, prop.multiProcessorCount,
              static_cast<double>(prop.l2CacheSize) / (1024.0 * 1024.0));
  std::printf("Config: rounds=%d, warmup=%d, meas_seed=%u, data_seed=%u, threads=%d, requested_fg_delay_us=%d\n",
              cfg.rounds, cfg.warmup, cfg.seed, cfg.data_seed, cfg.threads, cfg.fg_delay_us);
  std::printf("FG Embedding-Bag: rows=%zu x dim=%zu, bags=%zu x bag_size=%zu (%d blocks x %d threads; batch kernel latency)\n",
              cfg.num_rows, cfg.emb_dim, cfg.num_bags, cfg.bag_size, cfg.fg_blocks, cfg.threads);
  std::printf("FG Allocations: table=%.2f MiB (%zu B) | uint32 indices=%.2f KiB (%zu B) | output=%.2f KiB (%zu B)\n",
              static_cast<double>(fg_table_bytes) / (1024.0 * 1024.0), fg_table_bytes,
              static_cast<double>(fg_indices_bytes) / 1024.0, fg_indices_bytes,
              static_cast<double>(fg_out_bytes) / 1024.0, fg_out_bytes);
  std::printf("FG Logical Table Reads/Batch: %.2f MiB (%zu B) — NOT measured DRAM traffic\n",
              static_cast<double>(fg_logical_table_read_bytes) / (1024.0 * 1024.0),
              fg_logical_table_read_bytes);
  std::printf("BG Streaming (100%% bulk writes): %zu MiB x %d passes (%d blocks) | "
              "logical traffic/trial=%.2f MiB (checksum stores=%.2f KiB, excluded; NOT measured DRAM BW)\n",
              cfg.bg_mb, cfg.bg_passes, cfg.bg_blocks,
              bg_eff_rw_bytes / (1024.0 * 1024.0),
              static_cast<double>(bg_checksum_bytes) / 1024.0);

  cudaStream_t fg_stream = nullptr;
  cudaStream_t bg_stream = nullptr;
  CUDA_CHECK(cudaStreamCreateWithFlags(&fg_stream, cudaStreamNonBlocking));
  CUDA_CHECK(cudaStreamCreateWithFlags(&bg_stream, cudaStreamNonBlocking));

  // Deterministic embedding table in [-16, 16]/256 (exact float32 sums for 64-entry bags)
  // and uniformly sampled row indices (duplicates allowed) using separate data_seed.
  std::mt19937 data_rng(cfg.data_seed);
  std::uniform_int_distribution<int> val_dist(-16, 16);
  std::uniform_int_distribution<uint32_t> row_dist(0u, static_cast<uint32_t>(cfg.num_rows - 1));

  std::vector<int32_t> h_table_int(fg_table_elems);
  std::vector<float> h_table(fg_table_elems);
  for (size_t i = 0; i < fg_table_elems; ++i) {
    int32_t iv = val_dist(data_rng);
    h_table_int[i] = iv;
    h_table[i] = static_cast<float>(iv) / 256.0f;
  }

  std::vector<uint32_t> h_indices(fg_indices_elems);
  for (size_t i = 0; i < fg_indices_elems; ++i) {
    h_indices[i] = row_dist(data_rng);
  }

  // Independent CPU reference via exact integer accumulation followed by / 256.0f.
  std::vector<float> expected_fg_out(fg_out_elems, 0.0f);
  for (size_t b = 0; b < cfg.num_bags; ++b) {
    for (size_t d = 0; d < cfg.emb_dim; ++d) {
      int32_t acc = 0;
      for (size_t k = 0; k < cfg.bag_size; ++k) {
        uint32_t row = h_indices[b * cfg.bag_size + k];
        acc += h_table_int[static_cast<size_t>(row) * cfg.emb_dim + d];
      }
      expected_fg_out[b * cfg.emb_dim + d] = static_cast<float>(acc) / 256.0f;
    }
  }

  std::vector<uint32_t> expected_bg_checksum(bg_total_threads, 0u);
  const uint32_t pass_u32 = static_cast<uint32_t>(cfg.bg_passes);
  const uint32_t delta_sum_u32 =
      static_cast<uint32_t>((static_cast<uint64_t>(cfg.bg_passes) * (cfg.bg_passes + 1ULL)) / 2ULL);
  for (size_t tid = 0; tid < bg_total_threads; ++tid) {
    uint32_t sum_v = 0u;
    uint32_t cnt = 0u;
    for (size_t i = tid; i < bg_elems; i += bg_total_threads) {
      sum_v += static_cast<uint32_t>((i * 17ULL + 3ULL) & 0xFFFFULL);
      ++cnt;
    }
    expected_bg_checksum[tid] = sum_v * pass_u32 + cnt * delta_sum_u32;
  }

  float* d_fg_table = nullptr;
  uint32_t* d_fg_indices = nullptr;
  float* d_fg_out = nullptr;
  float* d_fg_sink = nullptr;
  uint32_t* d_bg_in = nullptr;
  uint32_t* d_bg_out = nullptr;
  uint32_t* d_bg_checksum = nullptr;
  BlockTiming* d_fg_timings = nullptr;
  BlockTiming* d_bg_timings = nullptr;

  CUDA_CHECK(cudaMalloc(&d_fg_table, fg_table_bytes));
  CUDA_CHECK(cudaMalloc(&d_fg_indices, fg_indices_bytes));
  CUDA_CHECK(cudaMalloc(&d_fg_out, fg_out_bytes));
  CUDA_CHECK(cudaMalloc(&d_fg_sink, fg_total_threads * sizeof(float)));
  CUDA_CHECK(cudaMalloc(&d_bg_in, bg_bytes));
  CUDA_CHECK(cudaMalloc(&d_bg_out, bg_bytes));
  CUDA_CHECK(cudaMalloc(&d_bg_checksum, bg_checksum_bytes));
  CUDA_CHECK(cudaMalloc(&d_fg_timings, static_cast<size_t>(cfg.fg_blocks) * sizeof(BlockTiming)));
  CUDA_CHECK(cudaMalloc(&d_bg_timings, static_cast<size_t>(cfg.bg_blocks) * sizeof(BlockTiming)));

  CUDA_CHECK(cudaMemcpy(d_fg_table, h_table.data(), fg_table_bytes, cudaMemcpyHostToDevice));
  CUDA_CHECK(cudaMemcpy(d_fg_indices, h_indices.data(), fg_indices_bytes, cudaMemcpyHostToDevice));
  init_bg_kernel<<<128, 256, 0, bg_stream>>>(d_bg_in, d_bg_out, bg_elems);
  CUDA_CHECK(cudaGetLastError());
  CUDA_CHECK(cudaDeviceSynchronize());

  cudaEvent_t fg_start, fg_stop, bg_start, bg_stop;
  CUDA_CHECK(cudaEventCreate(&fg_start));
  CUDA_CHECK(cudaEventCreate(&fg_stop));
  CUDA_CHECK(cudaEventCreate(&bg_start));
  CUDA_CHECK(cudaEventCreate(&bg_stop));

  std::vector<BlockTiming> h_fg_timings(static_cast<size_t>(cfg.fg_blocks));
  std::vector<BlockTiming> h_bg_timings(static_cast<size_t>(cfg.bg_blocks));
  std::vector<float> h_fg_out(fg_out_elems);
  std::vector<uint32_t> h_bg_out(bg_elems);
  std::vector<uint32_t> h_bg_checksum(bg_total_threads);

  auto launch_bg_wp = [&](auto wp_tag, BgPolicy pol) {
    constexpr int WP = decltype(wp_tag)::value;
    switch (pol) {
      case BgPolicy::DEFAULT:
        bg_stream_kernel<false, false, WP><<<cfg.bg_blocks, cfg.threads, 0, bg_stream>>>(
            d_bg_in, d_bg_out, d_bg_checksum, bg_elems, cfg.bg_passes, d_bg_timings);
        break;
      case BgPolicy::LOAD_CS:
        bg_stream_kernel<true, false, WP><<<cfg.bg_blocks, cfg.threads, 0, bg_stream>>>(
            d_bg_in, d_bg_out, d_bg_checksum, bg_elems, cfg.bg_passes, d_bg_timings);
        break;
      case BgPolicy::STORE_CS:
        bg_stream_kernel<false, true, WP><<<cfg.bg_blocks, cfg.threads, 0, bg_stream>>>(
            d_bg_in, d_bg_out, d_bg_checksum, bg_elems, cfg.bg_passes, d_bg_timings);
        break;
      case BgPolicy::BOTH_CS:
        bg_stream_kernel<true, true, WP><<<cfg.bg_blocks, cfg.threads, 0, bg_stream>>>(
            d_bg_in, d_bg_out, d_bg_checksum, bg_elems, cfg.bg_passes, d_bg_timings);
        break;
      case BgPolicy::NONE:
        return;
    }
    CUDA_CHECK(cudaGetLastError());
  };

  auto launch_bg = [&](BgPolicy pol) {
    launch_bg_wp(std::integral_constant<int, 100>{}, pol);
  };

  auto prime_fg = [&]() {
    fg_prime_table_kernel<<<cfg.fg_blocks, cfg.threads, 0, fg_stream>>>(
        d_fg_table, d_fg_sink, fg_table_elems);
    CUDA_CHECK(cudaGetLastError());
    CUDA_CHECK(cudaStreamSynchronize(fg_stream));
  };

  auto run_once = [&](Mode mode, bool record_metrics, TrialRow* row_out) {
    const bool has_fg = mode_has_fg(mode);
    const bool has_bg = mode_has_bg(mode);
    const BgPolicy pol = mode_policy(mode);

    // Clear per-block timing buffers and prime FG consistently outside measurement.
    if (has_fg) {
      CUDA_CHECK(cudaMemsetAsync(d_fg_timings, 0,
                                 static_cast<size_t>(cfg.fg_blocks) * sizeof(BlockTiming),
                                 fg_stream));
      prime_fg();
    }
    if (has_bg) {
      CUDA_CHECK(cudaMemsetAsync(d_bg_timings, 0,
                                 static_cast<size_t>(cfg.bg_blocks) * sizeof(BlockTiming),
                                 bg_stream));
    }
    CUDA_CHECK(cudaDeviceSynchronize());

    // Launch order: BG first, then FG immediately on separate nonblocking stream.
    if (has_bg) {
      CUDA_CHECK(cudaEventRecord(bg_start, bg_stream));
      launch_bg(pol);
      CUDA_CHECK(cudaEventRecord(bg_stop, bg_stream));
    }
    if (has_fg) {
      // Always launch minimal delay kernel (returns immediately when 0 us); excluded from FG event & span.
      fg_delay_kernel<<<1, 1, 0, fg_stream>>>(
          static_cast<unsigned long long>(cfg.fg_delay_us) * 1000ULL);
      CUDA_CHECK(cudaGetLastError());
      CUDA_CHECK(cudaEventRecord(fg_start, fg_stream));
      fg_embedding_bag_kernel<<<cfg.fg_blocks, cfg.threads, 0, fg_stream>>>(
          d_fg_table, d_fg_indices, d_fg_out, cfg.num_bags, cfg.bag_size, d_fg_timings);
      CUDA_CHECK(cudaGetLastError());
      CUDA_CHECK(cudaEventRecord(fg_stop, fg_stream));
    }

    if (has_fg) CUDA_CHECK(cudaStreamSynchronize(fg_stream));
    if (has_bg) CUDA_CHECK(cudaStreamSynchronize(bg_stream));

    if (!record_metrics || !row_out) return;

    row_out->mode = mode;
    UnionSummary fg_u, bg_u;
    bool ok = true;

    if (has_fg) {
      float fg_ev = 0.0f;
      CUDA_CHECK(cudaEventElapsedTime(&fg_ev, fg_start, fg_stop));
      CUDA_CHECK(cudaMemcpy(h_fg_timings.data(), d_fg_timings,
                            static_cast<size_t>(cfg.fg_blocks) * sizeof(BlockTiming),
                            cudaMemcpyDeviceToHost));
      fg_u = build_union(h_fg_timings);
      ok = ok && fg_u.valid;
      row_out->fg_event_ms = fg_ev;
      row_out->fg_gpu_span_ms = static_cast<double>(fg_u.span_ns) / 1e6;
      row_out->fg_union_ms = static_cast<double>(fg_u.union_ns) / 1e6;
      row_out->fg_unique_sms = fg_u.sms.size();
    }
    if (has_bg) {
      float bg_ev = 0.0f;
      CUDA_CHECK(cudaEventElapsedTime(&bg_ev, bg_start, bg_stop));
      CUDA_CHECK(cudaMemcpy(h_bg_timings.data(), d_bg_timings,
                            static_cast<size_t>(cfg.bg_blocks) * sizeof(BlockTiming),
                            cudaMemcpyDeviceToHost));
      bg_u = build_union(h_bg_timings);
      ok = ok && bg_u.valid;
      row_out->bg_event_ms = bg_ev;
      row_out->bg_gpu_span_ms = static_cast<double>(bg_u.span_ns) / 1e6;
      row_out->bg_eff_rw_gbps =
          bg_eff_rw_bytes / (static_cast<double>(bg_ev) * 1e-3) / 1e9;
      row_out->bg_unique_sms = bg_u.sms.size();
    }
    if (has_fg && has_bg && fg_u.valid && bg_u.valid) {
      uint64_t ov_ns = intersect_unions_ns(fg_u.intervals, bg_u.intervals);
      row_out->block_overlap_ms = static_cast<double>(ov_ns) / 1e6;
      row_out->block_overlap_pct_of_fg =
          100.0 * static_cast<double>(ov_ns) / static_cast<double>(fg_u.union_ns);
      row_out->shared_sms = count_shared_sms(fg_u.sms, bg_u.sms);
      row_out->partial_overlap = (row_out->block_overlap_pct_of_fg < cfg.partial_ov_thresh);
      int64_t headstart_ns = static_cast<int64_t>(fg_u.min_start_ns) -
                             static_cast<int64_t>(bg_u.min_start_ns);
      row_out->actual_bg_headstart_us = static_cast<double>(headstart_ns) / 1e3;
      row_out->has_headstart = true;
    }
    row_out->valid_intervals = ok;
  };

  const std::vector<Mode> all_modes = {
      Mode::FG_SOLO,
      Mode::BG_SOLO_DEFAULT,
      Mode::BG_SOLO_LOAD_CS,
      Mode::BG_SOLO_STORE_CS,
      Mode::BG_SOLO_BOTH_CS,
      Mode::FG_PLUS_BG_DEFAULT,
      Mode::FG_PLUS_BG_LOAD_CS,
      Mode::FG_PLUS_BG_STORE_CS,
      Mode::FG_PLUS_BG_BOTH_CS,
  };

  // --- Phase 1: Per-configuration correctness validation (outside timing) ---
  std::printf("\n=== Per-Configuration Validation (Outside Timing) ===\n");
  bool all_valid = true;
  for (Mode m : all_modes) {
    const bool has_fg = mode_has_fg(m);
    const bool has_bg = mode_has_bg(m);

    fill_fg_sentinel_kernel<<<128, 256, 0, fg_stream>>>(d_fg_out, fg_out_elems);
    CUDA_CHECK(cudaGetLastError());
    CUDA_CHECK(cudaMemset(d_bg_checksum, 0, bg_checksum_bytes));
    fill_sentinel_kernel<<<128, 256, 0, bg_stream>>>(d_bg_out, bg_elems);
    CUDA_CHECK(cudaGetLastError());
    CUDA_CHECK(cudaDeviceSynchronize());
    run_once(m, false, nullptr);

    size_t fg_bad = 0;
    size_t bg_cksum_bad = 0;
    size_t bg_written_bad = 0;
    size_t bg_sentinel_bad = 0;
    if (has_fg) {
      CUDA_CHECK(cudaMemcpy(h_fg_out.data(), d_fg_out, fg_out_bytes, cudaMemcpyDeviceToHost));
      for (size_t idx = 0; idx < fg_out_elems; ++idx) {
        if (h_fg_out[idx] != expected_fg_out[idx]) ++fg_bad;
      }
    }
    if (has_bg) {
      CUDA_CHECK(cudaMemcpy(h_bg_checksum.data(), d_bg_checksum,
                            bg_checksum_bytes, cudaMemcpyDeviceToHost));
      for (size_t tid = 0; tid < bg_total_threads; ++tid) {
        if (h_bg_checksum[tid] != expected_bg_checksum[tid]) ++bg_cksum_bad;
      }
      CUDA_CHECK(cudaMemcpy(h_bg_out.data(), d_bg_out, bg_bytes, cudaMemcpyDeviceToHost));
      for (size_t i = 0; i < bg_elems; ++i) {
        bool should_write = (cfg.write_percent == 100) ||
                            (cfg.write_percent == 25 && (((i >> 5) & 3ULL) == 0ULL));
        if (should_write) {
          uint32_t exp = static_cast<uint32_t>(((i * 17ULL + 3ULL) & 0xFFFFULL) + cfg.bg_passes);
          if (h_bg_out[i] != exp) ++bg_written_bad;
        } else {
          if (h_bg_out[i] != kBgSentinel) ++bg_sentinel_bad;
        }
      }
    }
    bool pass = (fg_bad == 0 && bg_cksum_bad == 0 && bg_written_bad == 0 && bg_sentinel_bad == 0);
    all_valid = all_valid && pass;
    std::printf("%-22s | %s (fg_bad=%zu/%zu, bg_cksum_bad=%zu/%zu, written_bad=%zu, sentinel_bad=%zu)\n",
                mode_name(m), pass ? "PASS" : "FAIL",
                fg_bad, has_fg ? fg_out_elems : size_t{0},
                bg_cksum_bad, has_bg ? bg_total_threads : size_t{0},
                bg_written_bad, bg_sentinel_bad);
  }
  if (!all_valid) {
    std::fprintf(stderr, "[ERROR] Validation failed. Aborting benchmark.\n");
    return EXIT_FAILURE;
  }

  // --- Phase 2: Warm up all 5 configurations ---
  for (int w = 0; w < cfg.warmup; ++w) {
    for (Mode m : all_modes) {
      run_once(m, false, nullptr);
    }
  }

  // --- Phase 3: Seeded randomized rounds ---
  std::mt19937 rng(cfg.seed);
  std::vector<TrialRow> rows;
  rows.reserve(static_cast<size_t>(cfg.rounds) * all_modes.size());
  int rejected_trials = 0;

  for (int r = 0; r < cfg.rounds; ++r) {
    std::vector<Mode> order = all_modes;
    std::shuffle(order.begin(), order.end(), rng);
    for (int k = 0; k < static_cast<int>(order.size()); ++k) {
      TrialRow row;
      row.round = r;
      row.exec_order = k;
      run_once(order[k], true, &row);
      if (!row.valid_intervals) {
        ++rejected_trials;
        std::fprintf(stderr,
                     "[WARN] Rejected invalid timestamp interval: round=%d order=%d mode=%s\n",
                     r, k, mode_name(order[k]));
      }
      rows.push_back(row);
    }
  }

  // --- Write raw CSV ---
  std::ofstream ofs(cfg.csv_path);
  ofs << "round,exec_order,write_percent,requested_fg_delay_us,config,bg_policy,"
      << "fg_event_ms,fg_gpu_span_ms,fg_union_ms,bg_event_ms,bg_gpu_span_ms,"
      << "bg_eff_logical_rw_gbps,actual_bg_headstart_us,block_overlap_ms,"
      << "block_overlap_pct_of_fg,partial_overlap,fg_unique_sms,bg_unique_sms,shared_sms,valid_intervals\n";
  ofs << std::fixed << std::setprecision(4);
  for (const auto& row : rows) {
    ofs << row.round << "," << row.exec_order << "," << cfg.write_percent << ","
        << cfg.fg_delay_us << "," << mode_name(row.mode) << "," << policy_name(row.mode) << ","
        << row.fg_event_ms << "," << row.fg_gpu_span_ms << "," << row.fg_union_ms << ","
        << row.bg_event_ms << "," << row.bg_gpu_span_ms << "," << row.bg_eff_rw_gbps << ",";
    if (row.has_headstart && row.valid_intervals) {
      ofs << row.actual_bg_headstart_us;
    } else {
      ofs << "NA";
    }
    ofs << "," << row.block_overlap_ms << "," << row.block_overlap_pct_of_fg << ","
        << (row.partial_overlap ? 1 : 0) << "," << row.fg_unique_sms << ","
        << row.bg_unique_sms << "," << row.shared_sms << ","
        << (row.valid_intervals ? 1 : 0) << "\n";
  }
  ofs.close();

  if (!cfg.meta_path.empty()) {
    int rt_ver = 0, drv_ver = 0;
    CUDA_CHECK(cudaRuntimeGetVersion(&rt_ver));
    CUDA_CHECK(cudaDriverGetVersion(&drv_ver));
    std::ofstream mfs(cfg.meta_path);
    mfs << "{\n"
        << "  \"gpu_name\": \"" << prop.name << "\",\n"
        << "  \"compute_capability\": \"" << prop.major << "." << prop.minor << "\",\n"
        << "  \"sm_count\": " << prop.multiProcessorCount << ",\n"
        << "  \"l2_cache_bytes\": " << prop.l2CacheSize << ",\n"
        << "  \"cuda_runtime_version\": " << rt_ver << ",\n"
        << "  \"cuda_driver_version\": " << drv_ver << ",\n"
        << "  \"nvcc_version\": \"" << cfg.nvcc_ver << "\",\n"
        << "  \"source_sha256\": \"" << cfg.src_hash << "\",\n"
        << "  \"rounds\": " << cfg.rounds << ",\n"
        << "  \"warmup\": " << cfg.warmup << ",\n"
        << "  \"seed\": " << cfg.seed << ",\n"
        << "  \"data_seed\": " << cfg.data_seed << ",\n"
        << "  \"fg_workload\": \"embedding_bag_sum_fp32\",\n"
        << "  \"num_rows\": " << cfg.num_rows << ",\n"
        << "  \"emb_dim\": " << cfg.emb_dim << ",\n"
        << "  \"num_bags\": " << cfg.num_bags << ",\n"
        << "  \"bag_size\": " << cfg.bag_size << ",\n"
        << "  \"fg_table_bytes\": " << fg_table_bytes << ",\n"
        << "  \"fg_indices_bytes\": " << fg_indices_bytes << ",\n"
        << "  \"fg_output_bytes\": " << fg_out_bytes << ",\n"
        << "  \"fg_logical_table_read_bytes_per_batch\": " << fg_logical_table_read_bytes << ",\n"
        << "  \"fg_blocks\": " << cfg.fg_blocks << ",\n"
        << "  \"bg_mb\": " << cfg.bg_mb << ",\n"
        << "  \"bg_passes\": " << cfg.bg_passes << ",\n"
        << "  \"bg_blocks\": " << cfg.bg_blocks << ",\n"
        << "  \"threads\": " << cfg.threads << ",\n"
        << "  \"write_percent\": " << cfg.write_percent << ",\n"
        << "  \"requested_fg_delay_us\": " << cfg.fg_delay_us << ",\n"
        << "  \"bg_logical_read_bytes_per_trial\": " << static_cast<uint64_t>(bg_read_bytes) << ",\n"
        << "  \"bg_logical_bulk_write_bytes_per_trial\": " << static_cast<uint64_t>(bg_bulk_write_bytes) << ",\n"
        << "  \"bg_checksum_store_bytes_per_trial\": " << bg_checksum_bytes << ",\n"
        << "  \"partial_overlap_threshold_pct\": " << cfg.partial_ov_thresh << ",\n"
        << "  \"rejected_trials\": " << rejected_trials << ",\n"
        << "  \"csv_path\": \"" << cfg.csv_path << "\"\n"
        << "}\n";
    mfs.close();
  }

  // --- Aggregate valid samples only ---
  auto collect = [&](Mode m, auto getter) {
    std::vector<double> v;
    for (const auto& row : rows) {
      if (row.mode == m && row.valid_intervals) v.push_back(getter(row));
    }
    return v;
  };

  auto fg_solo_span = collect(Mode::FG_SOLO, [](const TrialRow& r) { return r.fg_gpu_span_ms; });
  auto fg_solo_ev = collect(Mode::FG_SOLO, [](const TrialRow& r) { return r.fg_event_ms; });
  double solo_span_p50 = percentile(fg_solo_span, 50.0);
  double solo_ev_p50 = percentile(fg_solo_ev, 50.0);

  std::printf("\n=== Foreground Batch Kernel GPU Span Latency (requested_fg_delay_us=%d; rejected=%d) ===\n",
              cfg.fg_delay_us, rejected_trials);
  print_lat_summary("FG_SOLO", fg_solo_span);
  for (Mode m : {Mode::FG_PLUS_BG_DEFAULT, Mode::FG_PLUS_BG_LOAD_CS,
                 Mode::FG_PLUS_BG_STORE_CS, Mode::FG_PLUS_BG_BOTH_CS}) {
    print_lat_summary(mode_name(m),
                      collect(m, [](const TrialRow& r) { return r.fg_gpu_span_ms; }),
                      solo_span_p50);
  }

  std::printf("\n=== Foreground Batch Kernel CUDA-Event Latency (excludes delay kernel) ===\n");
  print_lat_summary("FG_SOLO", fg_solo_ev);
  for (Mode m : {Mode::FG_PLUS_BG_DEFAULT, Mode::FG_PLUS_BG_LOAD_CS,
                 Mode::FG_PLUS_BG_STORE_CS, Mode::FG_PLUS_BG_BOTH_CS}) {
    print_lat_summary(mode_name(m),
                      collect(m, [](const TrialRow& r) { return r.fg_event_ms; }),
                      solo_ev_p50);
  }

  auto print_bg = [&](Mode m) {
    auto ev_ms = collect(m, [](const TrialRow& r) { return r.bg_event_ms; });
    double tot_s = std::accumulate(ev_ms.begin(), ev_ms.end(), 0.0) * 1e-3;
    double whole_job_gbps = (tot_s > 0.0)
        ? (bg_eff_rw_bytes * static_cast<double>(ev_ms.size())) / tot_s / 1e9
        : 0.0;
    std::printf("%-22s | n=%4zu | whole-job=%6.2f eff read+write GB/s\n",
                mode_name(m), ev_ms.size(), whole_job_gbps);
  };

  std::printf("\n=== Whole-Job BG Effective Logical Read + Bulk-Write Throughput (Not Measured DRAM BW) ===\n");
  for (Mode m : {Mode::BG_SOLO_DEFAULT, Mode::BG_SOLO_LOAD_CS,
                 Mode::BG_SOLO_STORE_CS, Mode::BG_SOLO_BOTH_CS,
                 Mode::FG_PLUS_BG_DEFAULT, Mode::FG_PLUS_BG_LOAD_CS,
                 Mode::FG_PLUS_BG_STORE_CS, Mode::FG_PLUS_BG_BOTH_CS}) {
    print_bg(m);
  }

  std::printf("\n=== Actual BG Head-Start (us), Block-Lifetime Overlap & Shared-SM Fraction ===\n");
  for (Mode m : {Mode::FG_PLUS_BG_DEFAULT, Mode::FG_PLUS_BG_LOAD_CS,
                 Mode::FG_PLUS_BG_STORE_CS, Mode::FG_PLUS_BG_BOTH_CS}) {
    auto hs = collect(m, [](const TrialRow& r) { return r.actual_bg_headstart_us; });
    auto pct = collect(m, [](const TrialRow& r) { return r.block_overlap_pct_of_fg; });
    auto part = collect(m, [](const TrialRow& r) { return r.partial_overlap ? 1.0 : 0.0; });
    auto sh = collect(m, [](const TrialRow& r) { return r.shared_sms > 0 ? 1.0 : 0.0; });
    double part_frac = part.empty() ? 0.0 :
        100.0 * std::accumulate(part.begin(), part.end(), 0.0) / static_cast<double>(part.size());
    double sh_frac = sh.empty() ? 0.0 :
        100.0 * std::accumulate(sh.begin(), sh.end(), 0.0) / static_cast<double>(sh.size());
    std::printf("%-22s | headstart_us=[%7.1f, p50=%7.1f, %7.1f] | ov=[%5.1f%%, p50=%5.1f%%, %5.1f%%] | partial(<%.0f%%)=%4.1f%% | shared_SM=%5.1f%%\n",
                mode_name(m),
                percentile(hs, 0.0), percentile(hs, 50.0), percentile(hs, 100.0),
                percentile(pct, 0.0), percentile(pct, 50.0), percentile(pct, 100.0),
                cfg.partial_ov_thresh, part_frac, sh_frac);
  }
  std::printf("Raw CSV written: %s (%zu rows)\n", cfg.csv_path.c_str(), rows.size());

  CUDA_CHECK(cudaEventDestroy(fg_start));
  CUDA_CHECK(cudaEventDestroy(fg_stop));
  CUDA_CHECK(cudaEventDestroy(bg_start));
  CUDA_CHECK(cudaEventDestroy(bg_stop));
  CUDA_CHECK(cudaFree(d_fg_table));
  CUDA_CHECK(cudaFree(d_fg_indices));
  CUDA_CHECK(cudaFree(d_fg_out));
  CUDA_CHECK(cudaFree(d_fg_sink));
  CUDA_CHECK(cudaFree(d_bg_in));
  CUDA_CHECK(cudaFree(d_bg_out));
  CUDA_CHECK(cudaFree(d_bg_checksum));
  CUDA_CHECK(cudaFree(d_fg_timings));
  CUDA_CHECK(cudaFree(d_bg_timings));
  CUDA_CHECK(cudaStreamDestroy(fg_stream));
  CUDA_CHECK(cudaStreamDestroy(bg_stream));

  return EXIT_SUCCESS;
}
