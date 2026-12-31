# CacheQoS — PTX Cache-Hint Study for Concurrent GPU Workloads

## Overview
CacheQoS investigates whether PTX streaming cache hints (`ld.global.cs` / `st.global.cs`) on a background streaming kernel reduce foreground latency during concurrent GPU execution on an NVIDIA Tesla T4 (`sm_75`, 40 SMs, 4 MiB L2, CUDA 13.0) while preserving background effective read+write throughput.

**Scope & caveats:**
- `.cs`, `.ca`, and `.wb` are **PTX cache hints**, **not** L2 bypass and **not** guaranteed hardware isolation.
- Overlap is measured as **block-lifetime overlap** from per-block `%globaltimer` intervals (not continuous memory activity).
- Throughput is **whole-job effective read+write GB/s**, not hardware-counter DRAM bandwidth.
- Outcomes depend on workload size, overlap, and background reuse; no universal gains or established novelty are claimed.

## Validated Source
- `stage4_experiments.cu` (SHA-256: `d893bc17bc1aaac99f254eb7fdcf5ecccdadb9d924af6053935100596b594bdc`) — preserved unchanged from Stage 4.

## Using `CacheQoS_Final.ipynb`
1. **Fresh live demo (no saved CSVs required):** Open `CacheQoS_Final.ipynb` on a Colab GPU runtime and run Sections 1–4. Fresh demo outputs are written to a unique `runs/live_demo_<timestamp>/` folder (never overwriting saved Stage 4 evidence), and `p99` at 100 rounds is labeled exploratory.
2. **Analyze packaged Stage 4 evidence:** Upload and unzip `CacheQoS_Stage5_Package.zip` into a folder (e.g., `packaged_evidence/`), set `SAVED_DATA_DIR = Path("packaged_evidence")` in Section 5, and run Section 5 to print exact unrounded tables and regenerate Figures 1–3.
3. **Optional full reproduction:** Set `RUN_FULL_REPRO = True` in Section 6; outputs are written to a unique `runs/full_repro_<timestamp>/` directory so saved Stage 4 evidence is never overwritten.

## Two-Minute Live Demo Script
1. **Problem (20s):** Concurrent foreground and streaming background kernels contend for the shared 4 MiB L2 cache and memory subsystem on Tesla T4, which has no hardware L2 persistence (`persistingL2CacheMaxSize = 0`).
2. **Default interference (20s):** Under default `.ca/.wb` caching (`FG_PLUS_BG_DEFAULT`), concurrent streaming slows foreground execution relative to `FG_SOLO`, verified with per-block `%globaltimer` block-lifetime overlap and shared-SM tracking.
3. **Four policy comparisons (30s):** Compare `DEFAULT` (`.ca/.wb`), `LOAD_CS` (`.cs/.wb`), `STORE_CS` (`.ca/.cs`), and `BOTH_CS` (`.cs/.cs`) with identical work and launch geometry, verified in emitted PTX and SASS.
4. **Measured improvement (25s):** Present the fresh 100-round live run (exploratory `p99`) separately from the saved 1,000-round × 3-seed Stage 4 tables and Figures 1 & 3 (unrounded improvements).
5. **Workload limits (25s):** Show Figure 2 (FG-size sweep past 4 MiB, distinguishing partial-overlap trial fraction from actual overlap %) and Figure 3 right panel (reuse-heavy 1 MiB × 512 BG). Because `.cs` is an evict-first hint rather than hard isolation, gains vary by workload.
