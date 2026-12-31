# CacheQoS Complete Presentation — Chapters & Share Guide

- **Video:** `CacheQoS_Complete_Presentation.mp4` (`1920×1080`, `30 fps`, H.264/AAC, `14:12`)
- **Subtitles:** `CacheQoS_Complete_Presentation.srt` (also burned in at the bottom for mobile/muted viewing)
- **Data Source:** 100% real empirical measurements from `OLD/CacheQoS_Final_T4.zip` (22 runs, 51,300 rows, 102/102 SHA-256 verified) plus verified live Colab T4 run `20261219_061319`

## Chapter Timestamps
- `00:00` — **Introduction & Big Picture**: CacheQoS: Taming GPU L2 Interference
- `00:32` — **The Problem: Shared L2 Contention**: Why Two Separate Streams Still Fight
- `01:18` — **Hardware Context: Tesla T4 (sm_75)**: Why We Can't Just Partition the Cache
- `01:59` — **What Is .cs? (PTX Cache Hints)**: What Do .ca, .wb, .cg, and .cs Actually Mean?
- `02:50` — **How It's Implemented (2×2 Inline PTX)**: Two Templates, Four Policies, Identical Work
- `03:51` — **PTX → SASS Disassembly Proof**: Proof the GPU Actually Honored Our Hints
- `04:39` — **How We Built & Measured Rigorously**: Experimental Pipeline & Anti-Noise Engineering
- `05:39` — **Live Animated Replay (150 Real Rounds)**: Watch 150 Real Rounds From stage4_main_seed42
- `06:33` — **Main Results: Super-Additive Synergy**: Why 1 + 0 Beats 2: The Super-Additive Surprise
- `07:38` — **Write-Pressure Negative Control**: 0% / 25% / 100% Writes: Proving Stores Trigger Synergy
- `08:33` — **Real AI Workload: Embedding-Bag**: Does It Work on Real AI Lookups? Embedding-Bag
- `09:27` — **Honest Limits: When .cs Breaks**: Where Streaming Hints Fail or Backfire
- `10:27` — **2×2 Summary & Forensic Carryover Catch**: All 22 Runs + A Huge Audit Discovery
- `11:21` — **How to Run It on Google Colab**: Reproduce Everything on Colab (Zero Zip Uploads!)
- `12:19` — **CacheQoS Studio Web App Demo**: Explore Offline in CacheQoS Studio (Zero Backend)
- `13:11` — **Team Cheat Sheet & Next Steps**: 60-Second Cheat Sheet & Honest Scope

## Quick Links for the Team
- **Run on Google Colab (zero zip upload):** Upload `colab/CacheQoS_Fresh_Run.ipynb`, pick **Tesla T4 GPU**, click **Run all** (`FAST_DEMO` finishes in ~68 s).
- **Open CacheQoS Studio locally (no GPU required):** `npm run preview --prefix frontend -- --port 4173`
