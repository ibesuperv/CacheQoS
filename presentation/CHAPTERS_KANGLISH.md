# CacheQoS Complete Presentation (Kanglish) — Chapters & Share Guide

- **Video:** `CacheQoS_Complete_Presentation_Kanglish.mp4` (`1920×1080`, `30 fps`, H.264/AAC, `11:40`)
- **Voice:** `kn-IN-GaganNeural` (rate `+4%`)
- **Subtitles:** `CacheQoS_Complete_Presentation_Kanglish.srt` (also burned in at the bottom for mobile/muted viewing)
- **Data Source:** 100% real empirical measurements from `OLD/CacheQoS_Final_T4.zip` (22 runs, 51,300 rows, 102/102 SHA-256 verified) plus verified live Colab T4 run `20261219_061319`

## Chapter Timestamps
- `00:00` — **Introduction & Big Picture**: CacheQoS: Taming GPU L2 Interference
- `00:32` — **The Problem: Shared L2 Contention**: Why Two Separate Streams Still Fight
- `01:17` — **Hardware Context: Tesla T4 (sm_75)**: Why We Can't Just Partition the Cache
- `01:53` — **What Is .cs? (PTX Cache Hints)**: What Do .ca, .wb, .cg, and .cs Actually Mean?
- `02:34` — **How It's Implemented (2×2 Inline PTX)**: Two Templates, Four Policies, Identical Work
- `03:10` — **PTX → SASS Disassembly Proof**: Proof the GPU Actually Honored Our Hints
- `03:53` — **How We Built & Measured Rigorously**: Experimental Pipeline & Anti-Noise Engineering
- `04:36` — **Live Animated Replay (150 Real Rounds)**: Watch 150 Real Rounds From stage4_main_seed42
- `05:26` — **Main Results: Super-Additive Synergy**: Why 1 + 0 Beats 2: The Super-Additive Surprise
- `06:19` — **Write-Pressure Negative Control**: 0% / 25% / 100% Writes: Proving Stores Trigger Synergy
- `07:05` — **Real AI Workload: Embedding-Bag**: Does It Work on Real AI Lookups? Embedding-Bag
- `07:46` — **Honest Limits: When .cs Breaks**: Where Streaming Hints Fail or Backfire
- `08:38` — **2×2 Summary & Forensic Carryover Catch**: All 22 Runs + A Huge Audit Discovery
- `09:25` — **How to Run It on Google Colab**: Reproduce Everything on Colab (Zero Zip Uploads!)
- `10:12` — **CacheQoS Studio Web App Demo**: Explore Offline in CacheQoS Studio (Zero Backend)
- `10:55` — **Team Cheat Sheet & Next Steps**: 60-Second Cheat Sheet & Honest Scope

## Quick Links for the Team
- **Run on Google Colab (zero zip upload):** Upload `colab/CacheQoS_Fresh_Run.ipynb`, pick **Tesla T4 GPU**, click **Run all** (`FAST_DEMO` finishes in ~68 s).
- **Open CacheQoS Studio locally (no GPU required):** `npm run preview --prefix frontend -- --port 4173`
