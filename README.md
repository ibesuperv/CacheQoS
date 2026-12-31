# CacheQoS

An empirical 2×2 factorial CUDA study of PTX load/store streaming hints (`.cs`) for mitigating shared L2 cache interference between concurrent GPU streams on an **NVIDIA Tesla T4 (`sm_75`, 40 SMs, 4 MiB L2)**.

> **Scope Note:** PTX `.cs`, `.ca`, and `.wb` are microarchitectural cache allocation/eviction hints—not guaranteed L2 bypass or hardware cache isolation. All results are scoped to the tested Tesla T4 workloads.

---

## Key Results (22 Confirmation Runs · 51,300 Valid Trials)

- **Main Synthetic (`2 MiB` FG vs `64 MiB` BG, 3 seeds × 1,000 rounds):**
  - `STORE_CS` alone is neutral (`~0%`).
  - `LOAD_CS` alone improves median latency (`+16.3%` to `+19.4%`) but exhibits cross-trial L2 carryover.
  - **`BOTH_CS` (joint load + store `.cs`)** cuts median latency by **`+35.02%` to `+35.65%`** (`4.13–4.19 ms → 2.66–2.72 ms`) and raises effective logical BG throughput by **`+8.3%` to `+8.4%`**.
- **ISA Verification (`cuobjdump --dump-sass`):** `.cs` loads and stores lower to Turing evict-first instructions **`LDG.E.EF.SYS`** and **`STG.E.EF.SYS`**.
- **Controls & Real Workload:**
  - `0%` bulk-write negative control removes the 2×2 interaction (`Δ_int ≈ 0`).
  - **FP32 Embedding-Bag:** `BOTH_CS` reduces batch latency by **`+5.37%` to `+6.40%`**, and retains **`+8.90%` to `+9.08%`** under a `1 ms` BG head-start where single-factor hints collapse to `~0%`.
- **Failure Boundaries:** Avoid `.cs` when FG reaches L2 capacity (`≥ 4 MiB`, `−1.20%` to `−1.29%`) or when BG reuses small `1 MiB` buffers (`−19.9%` logical BG drop with `LOAD_CS`).

---

## How to Run (Colab → Web UI)

### Step 1: Run the Benchmarks on Google Colab (Tesla T4)
1. Open [Google Colab](https://colab.research.google.com/) and upload [`colab/CacheQoS_Fresh_Run.ipynb`](colab/CacheQoS_Fresh_Run.ipynb).
2. Go to **Runtime → Change runtime type → T4 GPU**.
3. Run all 6 cells in order (`RUN_MODE = "FAST_DEMO"` takes **~68 seconds**; switch to `"FULL_CONFIRM"` for all 22 runs):
   - **Cell 1:** Checks `nvidia-smi` (Tesla T4) and `nvcc --version`.
   - **Cell 2:** Materializes all 4 verified `.cu` files and `analyze_and_export.py` with SHA-256 verification (no zip upload needed).
   - **Cell 3:** Compiles with `nvcc -O2 -arch=sm_75` and asserts `LDG.E.EF.SYS` / `STG.E.EF.SYS` in SASS.
   - **Cell 4:** Runs the CUDA benchmarks and saves raw CSVs + metadata.
   - **Cell 5:** Runs `analyze_and_export.py` and **automatically downloads `dashboard_data.json`** to your browser.
   - **Cell 6:** Displays quick inline sanity plots.

### Step 2: Launch the Interactive Web UI & Upload `dashboard_data.json`
Prerequisites: **Node.js** installed locally.

```bash
cd "New folder"
npm install --legacy-peer-deps
npm run dev
```

1. Open the local URL printed by Vite (e.g., `http://localhost:3000` or `http://127.0.0.1:5174`).
2. Drag and drop (or select) the **`dashboard_data.json`** file downloaded from Colab.
3. Explore **Overview**, **Write Pressure (0/25/100%)**, **Embedding-Bag**, and **Diagnostics**.

---

## Repository Structure

```text
├── colab/
│   ├── CacheQoS_Fresh_Run.ipynb     # Self-contained 6-cell Colab notebook (zero zip uploads)
│   ├── analyze_and_export.py        # Standalone Python analyzer -> dashboard_data.json
│   └── src/                         # 4 CUDA C++17 benchmarks (stage4, write_pressure, embedding_bag, headstart)
├── New folder/                      # Interactive React + Vite + Recharts UI
├── presentation/                    # Examiner PowerPoint decks & build scripts
├── report_cacheqos/                 # 34-page RVCE LaTeX report & print-ready figures
└── OLD/                             # Original frozen T4 archive (read-only)
```
