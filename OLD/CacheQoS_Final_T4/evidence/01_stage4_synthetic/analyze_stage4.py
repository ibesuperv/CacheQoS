import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

POLICIES = ["DEFAULT", "LOAD_CS", "STORE_CS", "BOTH_CS"]
POLICY_COLORS = {
    "FG_SOLO": "#4c566a",
    "DEFAULT": "#d95f02",
    "LOAD_CS": "#1b9e77",
    "STORE_CS": "#7570b3",
    "BOTH_CS": "#e7298a",
}
# Distinct quadrant offsets so close policies (e.g. DEFAULT vs STORE_CS) never overlap
FIG3_OFFSETS = {
    "DEFAULT":  (-58,  18),
    "STORE_CS": ( 18, -22),
    "LOAD_CS":  (-58, -22),
    "BOTH_CS":  ( 18,  18),
}

def load_run(data_dir: Path, csv_name: str, meta_name: str):
    csv_path = data_dir / csv_name
    meta_path = data_dir / meta_name
    if not csv_path.exists() or not meta_path.exists():
        print(f"[MISSING] {csv_path} or {meta_path} — skipping (not fabricated).")
        return None
    df = pd.read_csv(csv_path)
    meta = json.loads(meta_path.read_text())
    valid = df[df["valid_intervals"] == 1].copy()
    bg_bytes = 2.0 * meta["bg_mb"] * (1024.0 ** 2) * meta["bg_passes"]

    solo = valid[valid["config"] == "FG_SOLO"]["fg_gpu_span_ms"].to_numpy()
    s_p50, s_p95, s_p99 = np.percentile(solo, [50, 95, 99])

    stats = {
        "meta": meta,
        "FG_SOLO": {"n": len(solo), "p50": s_p50, "p95": s_p95, "p99": s_p99},
    }
    for pol in POLICIES:
        c = valid[valid["config"] == f"FG_PLUS_BG_{pol}"]
        b = valid[valid["config"] == f"BG_SOLO_{pol}"]
        fg_vals = c["fg_gpu_span_ms"].to_numpy()
        p50, p95, p99 = np.percentile(fg_vals, [50, 95, 99])
        bg_conc_gbps = (bg_bytes * len(c)) / (c["bg_event_ms"].sum() * 1e-3) / 1e9
        bg_solo_gbps = (bg_bytes * len(b)) / (b["bg_event_ms"].sum() * 1e-3) / 1e9
        stats[pol] = {
            "n": len(c),
            "p50": p50, "p95": p95, "p99": p99,
            "p50_slowdown": p50 / s_p50,
            "p99_slowdown": p99 / s_p99,
            "bg_conc_gbps": bg_conc_gbps,
            "bg_solo_gbps": bg_solo_gbps,
            "ov_min": c["block_overlap_pct_of_fg"].min(),
            "ov_p50": c["block_overlap_pct_of_fg"].median(),
            "ov_max": c["block_overlap_pct_of_fg"].max(),
            "partial_trial_pct": 100.0 * c["partial_overlap"].mean(),
            "shared_sm_pct": 100.0 * (c["shared_sms"] > 0).mean(),
        }
    return stats

def run_analysis(data_dir: Path, fig_dir: Path, show_plots: bool = True):
    fig_dir.mkdir(parents=True, exist_ok=True)
    main_runs = {}
    print(f"=== SAVED STAGE 4 MAIN RUNS from '{data_dir}' (Unrounded % Changes vs DEFAULT) ===")
    for seed in [42, 123, 2026]:
        st = load_run(data_dir, f"stage4_main_seed{seed}.csv", f"stage4_main_seed{seed}.meta.json")
        if st is None:
            continue
        main_runs[seed] = st
        d, s = st["DEFAULT"], st["FG_SOLO"]
        print(f"\n--- Seed {seed} (FG_SOLO n={s['n']}: p50={s['p50']:.4f}, p95={s['p95']:.4f}, p99={s['p99']:.4f} ms) ---")
        rows = []
        for pol in POLICIES:
            p = st[pol]
            rows.append({
                "policy": pol, "n": p["n"],
                "p50_ms": f"{p['p50']:.3f}", "p50_vs_def": f"{(d['p50']-p['p50'])/d['p50']*100.0:+.2f}%",
                "p95_ms": f"{p['p95']:.3f}", "p95_vs_def": f"{(d['p95']-p['p95'])/d['p95']*100.0:+.2f}%",
                "p99_ms": f"{p['p99']:.3f}", "p99_vs_def": f"{(d['p99']-p['p99'])/d['p99']*100.0:+.2f}%",
                "bg_GBs": f"{p['bg_conc_gbps']:.2f}", "bg_vs_def": f"{(p['bg_conc_gbps']-d['bg_conc_gbps'])/d['bg_conc_gbps']*100.0:+.2f}%",
                "trials_partial_ov": f"{p['partial_trial_pct']:.1f}%",
                "ov_min_p50_pct": f"{p['ov_min']:.1f}/{p['ov_p50']:.1f}%",
                "shared_sm": f"{p['shared_sm_pct']:.1f}%",
            })
        print(pd.DataFrame(rows).to_string(index=False))

    sweep_runs = {}
    for kb in [512, 2048, 4096, 8192]:
        st = load_run(data_dir, f"stage4_fgsweep_{kb}k_seed42.csv", f"stage4_fgsweep_{kb}k_seed42.meta.json")
        if st is not None:
            sweep_runs[kb] = st

    reuse_run = load_run(data_dir, "stage4_bg_reuse_1mb_512p_seed42.csv",
                         "stage4_bg_reuse_1mb_512p_seed42.meta.json")

    # === Figure 1: Main-run FG latency across all 4 policies (per seed) ===
    if main_runs:
        fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.4))
        labels = ["FG_SOLO"] + POLICIES
        x = np.arange(len(labels))
        seeds_present = sorted(main_runs.keys())
        width = 0.25
        seed_colors = ["#2b8cbe", "#f03b20", "#31a354"]

        for ax, metric, title in zip(axes, ["p50", "p95", "p99"],
                                     ["Foreground p50 Latency", "Foreground p95 Latency", "Foreground p99 Latency"]):
            for idx, seed in enumerate(seeds_present):
                vals = [main_runs[seed][lab][metric] for lab in labels]
                offset = (idx - (len(seeds_present) - 1) / 2.0) * width
                ax.bar(x + offset, vals, width=width, label=f"seed {seed}",
                       color=seed_colors[idx % len(seed_colors)], alpha=0.88, edgecolor="black", linewidth=0.5)
            ax.set_title(title, fontsize=11, fontweight="bold")
            ax.set_xticks(x)
            ax.set_xticklabels(labels, rotation=22, ha="right", fontsize=9)
            ax.set_ylabel("GPU Span Latency (ms)")
            ax.grid(axis="y", linestyle="--", alpha=0.35)
        axes[0].legend(title="Saved Main Runs (1,000 rounds/seed)", fontsize=8, title_fontsize=8)
        fig.suptitle("Figure 1: Main-Run Foreground Latency by Cache Policy (Tesla T4, FG=2 MiB, BG=64 MiB x 8)",
                     fontsize=12, fontweight="bold", y=1.02)
        plt.tight_layout()
        fig.savefig(fig_dir / "fig1_main_fg_latency.png", dpi=300, bbox_inches="tight")
        if show_plots: plt.show()
        else: plt.close(fig)

    # === Figure 2: FG-size sensitivity, distinguishing partial-overlap trial % vs actual overlap % ===
    if sweep_runs:
        fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.0))
        present_kbs = sorted(sweep_runs.keys())
        for ax, metric, title in zip(axes, ["p50", "p99"],
                                     ["FG Size Sensitivity — p50 Latency", "FG Size Sensitivity — p99 Latency (100 rounds)"]):
            for key in ["FG_SOLO"] + POLICIES:
                ys = [sweep_runs[kb][key][metric] for kb in present_kbs]
                ls = "--" if key == "FG_SOLO" else "-"
                ax.plot(present_kbs, ys, marker="o", linestyle=ls, linewidth=1.8,
                        color=POLICY_COLORS[key], label=key)
                if key != "FG_SOLO":
                    for kb, y in zip(present_kbs, ys):
                        if sweep_runs[kb][key]["partial_trial_pct"] > 0.0:
                            ax.scatter([kb], [y], s=140, facecolors="none", edgecolors="red",
                                       linewidths=1.8, zorder=6)

            # One clean summary callout per FG size that has partial-overlap trials
            for kb in present_kbs:
                affected = [
                    (pol, sweep_runs[kb][pol]["partial_trial_pct"],
                     sweep_runs[kb][pol]["ov_min"], sweep_runs[kb][pol]["ov_p50"])
                    for pol in POLICIES if sweep_runs[kb][pol]["partial_trial_pct"] > 0.0
                ]
                if affected:
                    max_y = max(sweep_runs[kb][pol][metric] for pol, *_ in affected)
                    lines = [f"FG={kb} KiB partial-ov trials (<95% ov):"]
                    for pol, pt, omin, op50 in affected:
                        lines.append(f"  {pol}: {pt:.0f}% trials | ov min={omin:.0f}%, p50={op50:.0f}%")
                    ax.annotate(
                        "\n".join(lines),
                        xy=(kb, max_y),
                        xytext=(0, 14),
                        textcoords="offset points",
                        ha="center" if kb < 8192 else "right",
                        fontsize=7.2,
                        color="#990000",
                        bbox=dict(boxstyle="round,pad=0.3", fc="#fff5f5", ec="red", lw=0.8, alpha=0.92),
                        arrowprops=dict(arrowstyle="->", color="red", lw=0.8),
                    )

            ax.axvline(4096, color="gray", linestyle=":", linewidth=1.4, label="T4 L2 size (4096 KiB)")
            ax.scatter([], [], s=110, facecolors="none", edgecolors="red", linewidths=1.8,
                       label="Has trials with <95% block-lifetime overlap")
            ax.set_title(title, fontsize=11, fontweight="bold")
            ax.set_xlabel("Foreground Working Set Size (KiB)")
            ax.set_ylabel("GPU Span Latency (ms)")
            ax.set_xticks(present_kbs)
            ax.margins(y=0.28)
            ax.grid(True, linestyle="--", alpha=0.35)
        axes[0].legend(fontsize=7.8, loc="upper left")
        fig.suptitle("Figure 2: FG-Size Sensitivity — Partial-Overlap Trial Fraction vs. Block-Lifetime Overlap %",
                     fontsize=11.5, fontweight="bold", y=1.02)
        plt.tight_layout()
        fig.savefig(fig_dir / "fig2_fg_size_sensitivity.png", dpi=300, bbox_inches="tight")
        if show_plots: plt.show()
        else: plt.close(fig)

    # === Figure 3: FG latency vs whole-job BG effective read+write throughput (non-overlapping labels) ===
    if main_runs or reuse_run:
        fig, axes = plt.subplots(1, 2, figsize=(13.2, 4.9))
        ax0 = axes[0]
        if main_runs:
            seeds_sorted = sorted(main_runs)
            solo_p50_mean = float(np.mean([main_runs[s]["FG_SOLO"]["p50"] for s in seeds_sorted]))
            ax0.axhline(solo_p50_mean, color=POLICY_COLORS["FG_SOLO"], linestyle="--", linewidth=1.3,
                        label=f"Mean of per-seed FG_SOLO p50 ({len(seeds_sorted)} seeds): {solo_p50_mean:.2f} ms")
            for pol in POLICIES:
                xs = [main_runs[s][pol]["bg_conc_gbps"] for s in seeds_sorted]
                ys = [main_runs[s][pol]["p50"] for s in seeds_sorted]
                ax0.scatter(xs, ys, s=68, color=POLICY_COLORS[pol], label=pol,
                            edgecolor="black", linewidth=0.6, zorder=5)
                dx, dy = FIG3_OFFSETS[pol]
                ax0.annotate(
                    pol, xy=(float(np.mean(xs)), float(np.mean(ys))),
                    xytext=(dx, dy), textcoords="offset points",
                    fontsize=8.5, fontweight="bold", color=POLICY_COLORS[pol],
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=POLICY_COLORS[pol], lw=0.7, alpha=0.9),
                    arrowprops=dict(arrowstyle="-", color=POLICY_COLORS[pol], lw=0.9, alpha=0.8),
                )
            ax0.set_title("Streaming BG (64 MiB x 8 passes; 3 seeds plotted)", fontsize=10.5, fontweight="bold")
            ax0.set_xlabel("Whole-Job BG Effective Read+Write Throughput (GB/s)")
            ax0.set_ylabel("Foreground p50 GPU Span Latency (ms)")
            ax0.margins(x=0.24, y=0.24)
            ax0.grid(True, linestyle="--", alpha=0.35)
            ax0.legend(fontsize=7.8, loc="best")
        else:
            ax0.text(0.5, 0.5, "Main run CSVs missing", ha="center", va="center")

        ax1 = axes[1]
        if reuse_run:
            s_p50 = reuse_run["FG_SOLO"]["p50"]
            ax1.axhline(s_p50, color=POLICY_COLORS["FG_SOLO"], linestyle="--", linewidth=1.3,
                        label=f"FG_SOLO p50 (seed 42): {s_p50:.2f} ms")
            for pol in POLICIES:
                x_val = reuse_run[pol]["bg_conc_gbps"]
                y_val = reuse_run[pol]["p50"]
                ax1.scatter([x_val], [y_val], s=92, marker="D", color=POLICY_COLORS[pol],
                            label=pol, edgecolor="black", linewidth=0.6, zorder=5)
                dx, dy = FIG3_OFFSETS[pol]
                ax1.annotate(
                    pol, xy=(x_val, y_val), xytext=(dx, dy), textcoords="offset points",
                    fontsize=8.5, fontweight="bold", color=POLICY_COLORS[pol],
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=POLICY_COLORS[pol], lw=0.7, alpha=0.9),
                    arrowprops=dict(arrowstyle="-", color=POLICY_COLORS[pol], lw=0.9, alpha=0.8),
                )
            ax1.set_title("Reuse-Heavy BG (1 MiB x 512 passes; seed 42)", fontsize=10.5, fontweight="bold")
            ax1.set_xlabel("Whole-Job BG Effective Read+Write Throughput (GB/s)")
            ax1.set_ylabel("Foreground p50 GPU Span Latency (ms)")
            ax1.margins(x=0.24, y=0.24)
            ax1.grid(True, linestyle="--", alpha=0.35)
            ax1.legend(fontsize=7.8, loc="best")
        else:
            ax1.text(0.5, 0.5, "Reuse-heavy BG CSV missing", ha="center", va="center")

        fig.suptitle("Figure 3: Foreground Latency vs. Whole-Job BG Effective Throughput (Lower-Right Is Better)",
                     fontsize=11.5, fontweight="bold", y=1.02)
        plt.tight_layout()
        fig.savefig(fig_dir / "fig3_fg_latency_vs_bg_throughput.png", dpi=300, bbox_inches="tight")
        if show_plots: plt.show()
        else: plt.close(fig)

if __name__ == "__main__":
    d_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
    f_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("figures")
    run_analysis(d_dir, f_dir, show_plots=True)
