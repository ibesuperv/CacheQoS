# CacheQoS — Frozen Tesla T4 Cache-Hint Study & Reproducible Deliverable

## Scope & Methodological Boundaries
This package freezes our completed NVIDIA Tesla T4 (`sm_75`, 40 SMs, 4 MiB L2, CUDA 13.0) investigation into whether explicit PTX streaming cache hints (`ld.global.cs`, `st.global.cs`) on a background streaming kernel reduce foreground latency during concurrent execution on two nonblocking CUDA streams.

* **Cache hints, not hard isolation:** PTX `.cs`, `.ca`, and `.wb` are allocation/eviction hints—**not** L2 bypass, **not** guaranteed hardware isolation, and **not** an established exact microarchitectural L2 mechanism.
* **Overlap metric:** Reported overlap is **block-lifetime overlap** computed from unions of per-block `%globaltimer` intervals, not continuous memory-bus activity.
* **Throughput metric:** Background throughput is **whole-job effective logical read + bulk-write GB/s**, not hardware-counter DRAM bandwidth.
* **Hardware & novelty scope:** Results are scoped strictly to the tested Tesla T4 kernels and launch structures; no cross-GPU validation, universal gains, or publication novelty are claimed.

## Package Structure
* `CacheQoS_Final.ipynb` — Standalone validated notebook with embedded CUDA sources (`stage4_experiments.cu` sha256=`d893bc17bc1a`, `research_embedding_headstart.cu` sha256=`8da623c1f745`), saved-evidence analysis, and fresh live-demo cells.
* `evidence/` — Four frozen archive directories kept strictly separate (`01_stage4_synthetic`, `02_write_pressure`, `03_embedding_bag`, `04_embedding_headstart`).
* `evidence_catalog.json` & `PROVENANCE.json` — Explicit run index (confirmation vs. smoke separated), input archive hashes, and source-hash checks.
* `analyze_final_t4.py` & `figures/` — Reproducible analysis script and 5 figures generated directly from cataloged raw CSVs.
* `MANIFEST.json` / `MANIFEST.txt` — Full file inventory with byte sizes and SHA-256 hashes.

## Quick Usage
1. **Inspect frozen evidence:** Unzip `CacheQoS_Final_T4.zip`, set `EVIDENCE_ROOT = Path("CacheQoS_Final_T4")` in Section 2 of `CacheQoS_Final.ipynb`, and run Section 2 to regenerate all per-run tables and Figures 1–5.
2. **Run fresh live demo (no frozen files overwritten):** On a Colab T4 GPU runtime, run Sections 1 and 3 of `CacheQoS_Final.ipynb`. Fresh outputs are written strictly into `runs/live_demo_<timestamp>/`.
3. **Optional full reproduction:** Disabled by default (`RUN_FULL_REPRO = False` in Section 4); writes only to `runs/full_repro_<timestamp>/`.

## Two-Minute Demonstration Script
1. **Problem (20s):** On a Tesla T4 (4 MiB L2, no hardware L2 persistence), a concurrent bandwidth-heavy background kernel contends with a latency-sensitive foreground kernel even on separate nonblocking streams.
2. **Default interference & four policies (25s):** Using explicit PTX instructions (`DEFAULT`: `.ca/.wb`, `LOAD_CS`: `.cs/.wb`, `STORE_CS`: `.ca/.cs`, `BOTH_CS`: `.cs/.cs`) with identical loops and launch geometry, we measure randomized rounds with per-block `%globaltimer` block-lifetime overlap and paired-round savings.
3. **Synthetic & write-pressure diagnostics (30s):** Show Figure 1 (per-seed synthetic comparison), Figure 2 (capacity sweep with the 8 MiB partial-overlap qualification + reuse-heavy BG trade-off), and Figure 3 (0%/25%/100% write-pressure interaction).
4. **Application kernel & head-start control (25s):** Show Figure 4 (embedding-bag sum batch latency across separate runs) and Figure 5 (0 us vs. 1000 us requested delay with measured `actual_bg_headstart_us` kept separate from the original launch structure).
5. **Live run & honest limits (20s):** Point to the fresh live demo output in `runs/live_demo_<timestamp>/` (clearly separated from frozen evidence) and reiterate that `.cs` hints are workload- and architecture-dependent rather than guaranteed isolation.
