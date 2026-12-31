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
LABEL_OFFSETS = {
    "DEFAULT":  (-58,  18),
    "STORE_CS": ( 18, -22),
    "LOAD_CS":  (-58, -22),
    "BOTH_CS":  ( 18,  18),
}

def analyze_single_run(root: Path, entry: dict):
    csv_rel = entry.get("csv_rel")
    meta_rel = entry.get("meta_rel")
    if not csv_rel or not (root / csv_rel).exists() or not (root / meta_rel).exists():
        print(f"[MISSING] {csv_rel} or {meta_rel}")
        return None
    df = pd.read_csv(root / csv_rel)
    meta = json.loads((root / meta_rel).read_text())
    valid = df[df["valid_intervals"] == 1].copy()

    if "bg_logical_read_bytes_per_trial" in meta and "bg_logical_bulk_write_bytes_per_trial" in meta:
        bg_bytes = float(meta["bg_logical_read_bytes_per_trial"] + meta["bg_logical_bulk_write_bytes_per_trial"])
    else:
        wp = float(meta.get("write_percent", 100)) / 100.0
        bg_bytes = (1.0 + wp) * float(meta["bg_mb"]) * (1024.0 ** 2) * float(meta["bg_passes"])

    solo_df = valid[valid["config"] == "FG_SOLO"]
    s_span = solo_df["fg_gpu_span_ms"].to_numpy()
    s_ev = solo_df["fg_event_ms"].to_numpy()

    def_df = valid[valid["config"] == "FG_PLUS_BG_DEFAULT"][["round", "fg_gpu_span_ms", "fg_event_ms"]].rename(
        columns={"fg_gpu_span_ms": "def_span", "fg_event_ms": "def_ev"}
    )

    out = {
        "entry": entry,
        "meta": meta,
        "FG_SOLO": {
            "n": len(solo_df),
            "span_p50": float(np.percentile(s_span, 50)),
            "span_p95": float(np.percentile(s_span, 95)),
            "span_p99": float(np.percentile(s_span, 99)),
            "ev_p50": float(np.percentile(s_ev, 50)),
            "ev_p95": float(np.percentile(s_ev, 95)),
        },
    }
    for pol in POLICIES:
        c = valid[valid["config"] == f"FG_PLUS_BG_{pol}"]
        b = valid[valid["config"] == f"BG_SOLO_{pol}"]
        c_span = c["fg_gpu_span_ms"].to_numpy()
        c_ev = c["fg_event_ms"].to_numpy()
        bg_conc = (bg_bytes * len(c)) / (c["bg_event_ms"].sum() * 1e-3) / 1e9 if len(c) else np.nan
        bg_solo = (bg_bytes * len(b)) / (b["bg_event_ms"].sum() * 1e-3) / 1e9 if len(b) else np.nan

        # Paired-round savings vs DEFAULT (same randomized round ID)
        paired = c[["round", "fg_gpu_span_ms", "fg_event_ms"]].merge(def_df, on="round", how="inner")
        if len(paired) > 0:
            pair_span_pct = (paired["def_span"] - paired["fg_gpu_span_ms"]) / paired["def_span"] * 100.0
            pair_ev_pct = (paired["def_ev"] - paired["fg_event_ms"]) / paired["def_ev"] * 100.0
            paired_span_med_pct = float(np.median(pair_span_pct))
            paired_ev_med_pct = float(np.median(pair_ev_pct))
            win_frac = float((paired["fg_gpu_span_ms"] < paired["def_span"]).mean() * 100.0)
        else:
            paired_span_med_pct = paired_ev_med_pct = win_frac = np.nan

        if "partial_overlap" in c.columns:
            part_pct = float(100.0 * c["partial_overlap"].mean())
        else:
            part_pct = float(100.0 * (c["block_overlap_pct_of_fg"] < 95.0).mean())

        hs_vals = None
        if "actual_bg_headstart_us" in c.columns:
            hs_num = pd.to_numeric(c["actual_bg_headstart_us"], errors="coerce").dropna().to_numpy()
            if len(hs_num) > 0:
                hs_vals = (float(np.min(hs_num)), float(np.percentile(hs_num, 50)), float(np.max(hs_num)))

        out[pol] = {
            "n": len(c),
            "span_p50": float(np.percentile(c_span, 50)),
            "span_p95": float(np.percentile(c_span, 95)),
            "span_p99": float(np.percentile(c_span, 99)),
            "ev_p50": float(np.percentile(c_ev, 50)),
            "ev_p95": float(np.percentile(c_ev, 95)),
            "paired_span_med_pct": paired_span_med_pct,
            "paired_ev_med_pct": paired_ev_med_pct,
            "paired_win_pct": win_frac,
            "bg_conc_gbps": bg_conc,
            "bg_solo_gbps": bg_solo,
            "ov_min": float(c["block_overlap_pct_of_fg"].min()),
            "ov_p50": float(c["block_overlap_pct_of_fg"].median()),
            "ov_max": float(c["block_overlap_pct_of_fg"].max()),
            "partial_trial_pct": part_pct,
            "shared_sm_pct": float(100.0 * (c["shared_sms"] > 0).mean()),
            "headstart_us": hs_vals,
        }
    return out

def print_run_table(title: str, res: dict):
    s = res["FG_SOLO"]
    m = res["meta"]
    print(f"\n=== {title} ===")
    print(f"  file={res['entry']['csv_rel']} | seed={m.get('seed')} | data_seed={m.get('data_seed', 'N/A')} | "
          f"rounds={m.get('rounds')} | write%={m.get('write_percent', 100)} | "
          f"req_delay_us={m.get('requested_fg_delay_us', 'N/A')} | rejected={m.get('rejected_trials', 0)}")
    print(f"  FG_SOLO (n={s['n']}): span p50={s['span_p50']:.3f} / p95={s['span_p95']:.3f} ms | "
          f"event p50={s['ev_p50']:.3f} / p95={s['ev_p95']:.3f} ms")
    rows = []
    for pol in POLICIES:
        p = res[pol]
        hs_str = f"{p['headstart_us'][0]:.0f}/{p['headstart_us'][1]:.0f}/{p['headstart_us'][2]:.0f}" if p["headstart_us"] else "N/A"
        rows.append({
            "policy": pol, "n": p["n"],
            "span_p50/p95": f"{p['span_p50']:.3f}/{p['span_p95']:.3f}",
            "ev_p50/p95": f"{p['ev_p50']:.3f}/{p['ev_p95']:.3f}",
            "pair_save_p50": f"{p['paired_span_med_pct']:+.2f}%",
            "bg_eff_GBs": f"{p['bg_conc_gbps']:.2f}",
            "ov_min/p50": f"{p['ov_min']:.1f}/{p['ov_p50']:.1f}%",
            "part_ov_tr": f"{p['partial_trial_pct']:.1f}%",
            "headstart_us": hs_str,
        })
    print(pd.DataFrame(rows).to_string(index=False))

def run_all(root: Path, fig_dir: Path, show_plots: bool = True):
    fig_dir.mkdir(parents=True, exist_ok=True)
    catalog = json.loads((root / "evidence_catalog.json").read_text())

    # Analyze confirmation runs strictly separated by family, seed, and workload
    synth_main, synth_sweep, synth_reuse = [], [], []
    for e in catalog["01_stage4_synthetic"]["confirmation"]:
        res = analyze_single_run(root, e)
        if not res: continue
        fname = Path(e["csv_rel"]).name
        if "main" in fname: synth_main.append(res)
        elif "fgsweep" in fname: synth_sweep.append(res)
        elif "reuse" in fname: synth_reuse.append(res)

    wp_runs = [analyze_single_run(root, e) for e in catalog["02_write_pressure"]["confirmation"]]
    wp_runs = [r for r in wp_runs if r]

    emb_runs = [analyze_single_run(root, e) for e in catalog["03_embedding_bag"]["confirmation"]]
    emb_runs = [r for r in emb_runs if r]

    hs_runs = [analyze_single_run(root, e) for e in catalog["04_embedding_headstart"]["confirmation"]]
    hs_runs = [r for r in hs_runs if r]

    for r in sorted(synth_main, key=lambda x: x["meta"]["seed"]):
        print_run_table(f"01 Synthetic Main (seed={r['meta']['seed']})", r)
    for r in sorted(synth_sweep, key=lambda x: x["meta"]["fg_kb"]):
        print_run_table(f"01 Synthetic FG Sweep (fg_kb={r['meta']['fg_kb']} KiB)", r)
    for r in synth_reuse:
        print_run_table("01 Synthetic Reuse-Heavy BG (1 MiB x 512 passes)", r)
    for r in sorted(wp_runs, key=lambda x: (x["meta"].get("write_percent", 0), x["meta"].get("seed", 0))):
        print_run_table(f"02 Write-Pressure (write={r['meta'].get('write_percent')}%, seed={r['meta']['seed']})", r)
    for r in sorted(emb_runs, key=lambda x: (x["meta"].get("data_seed", 0), x["meta"].get("seed", 0))):
        print_run_table(f"03 Embedding-Bag (seed={r['meta']['seed']}, data_seed={r['meta'].get('data_seed')})", r)
    for r in sorted(hs_runs, key=lambda x: (x["meta"].get("requested_fg_delay_us", 0), x["meta"].get("seed", 0))):
        print_run_table(f"04 Head-Start Control (req_delay={r['meta'].get('requested_fg_delay_us')} us, seed={r['meta']['seed']})", r)

    # --- Figure 1: Synthetic Four-Policy Comparison (per seed, p50 & p95) ---
    if synth_main:
        synth_main = sorted(synth_main, key=lambda x: x["meta"]["seed"])
        fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.5))
        labels = ["FG_SOLO"] + POLICIES
        x = np.arange(len(labels))
        w = 0.25
        scols = ["#2b8cbe", "#f03b20", "#31a354"]
        for ax, mkey, title in zip(axes, ["span_p50", "span_p95"], ["Foreground p50 Span Latency", "Foreground p95 Span Latency"]):
            for i, r in enumerate(synth_main):
                vals = [r[lab][mkey] for lab in labels]
                ax.bar(x + (i - (len(synth_main)-1)/2)*w, vals, width=w,
                       label=f"seed {r['meta']['seed']} (n={r['DEFAULT']['n']})",
                       color=scols[i % len(scols)], alpha=0.88, edgecolor="black", lw=0.5)
            ax.set_title(title, fontsize=11, fontweight="bold")
            ax.set_xticks(x); ax.set_xticklabels(labels, rotation=20, ha="right")
            ax.set_ylabel("GPU Span Latency (ms)"); ax.grid(axis="y", ls="--", alpha=0.35)
        axes[0].legend(fontsize=8)
        fig.suptitle("Figure 1: Synthetic Four-Policy Comparison (T4, FG=2 MiB, BG=64 MiB x 8, Seeds Separate)",
                     fontsize=11.5, fontweight="bold", y=1.02)
        plt.tight_layout()
        fig.savefig(fig_dir / "fig1_synthetic_four_policy.png", dpi=300, bbox_inches="tight")
        if show_plots: plt.show()
        else: plt.close(fig)

    # --- Figure 2: Capacity Sweep (marking 8 MiB partial overlap) + Reuse-Heavy BG ---
    if synth_sweep or synth_reuse:
        fig, axes = plt.subplots(1, 2, figsize=(13.5, 4.8))
        ax0, ax1 = axes
        if synth_sweep:
            synth_sweep = sorted(synth_sweep, key=lambda x: x["meta"]["fg_kb"])
            kbs = [r["meta"]["fg_kb"] for r in synth_sweep]
            for key in ["FG_SOLO"] + POLICIES:
                ys = [r[key]["span_p50"] for r in synth_sweep]
                ax0.plot(kbs, ys, marker="o", ls="--" if key == "FG_SOLO" else "-", lw=1.8,
                         color=POLICY_COLORS[key], label=key)
                if key != "FG_SOLO":
                    for r, kb, y in zip(synth_sweep, kbs, ys):
                        if r[key]["partial_trial_pct"] > 0:
                            ax0.scatter([kb], [y], s=135, facecolors="none", edgecolors="red", lw=1.7, zorder=6)
            for r in synth_sweep:
                kb = r["meta"]["fg_kb"]
                aff = [(pol, r[pol]["partial_trial_pct"], r[pol]["ov_min"], r[pol]["ov_p50"])
                       for pol in POLICIES if r[pol]["partial_trial_pct"] > 0]
                if aff:
                    max_y = max(r[pol]["span_p50"] for pol, *_ in aff)
                    txt = f"FG={kb} KiB partial-ov trials (<95% ov):\n" + "\n".join(
                        f" {pol}: {pt:.0f}% trials (ov min={om:.0f}%, p50={op:.0f}%)" for pol, pt, om, op in aff
                    )
                    ax0.annotate(txt, xy=(kb, max_y), xytext=(-10 if kb >= 8192 else 0, 14),
                                 textcoords="offset points", ha="right" if kb >= 8192 else "center",
                                 fontsize=7.0, color="#990000",
                                 bbox=dict(boxstyle="round,pad=0.28", fc="#fff5f5", ec="red", lw=0.8),
                                 arrowprops=dict(arrowstyle="->", color="red", lw=0.8))
            ax0.axvline(4096, color="gray", ls=":", lw=1.4, label="T4 L2 (4096 KiB)")
            ax0.set_title("FG Capacity Sweep (p50 Span; Partial Overlap Marked)", fontsize=10.5, fontweight="bold")
            ax0.set_xlabel("FG Working Set (KiB)"); ax0.set_ylabel("FG p50 Span Latency (ms)")
            ax0.set_xticks(kbs); ax0.margins(y=0.28); ax0.grid(True, ls="--", alpha=0.35); ax0.legend(fontsize=7.5)

        if synth_reuse:
            rr = synth_reuse[0]
            ax1.axhline(rr["FG_SOLO"]["span_p50"], color=POLICY_COLORS["FG_SOLO"], ls="--", lw=1.3,
                        label=f"FG_SOLO p50 (seed {rr['meta']['seed']}): {rr['FG_SOLO']['span_p50']:.2f} ms")
            for pol in POLICIES:
                xv, yv = rr[pol]["bg_conc_gbps"], rr[pol]["span_p50"]
                ax1.scatter([xv], [yv], s=90, marker="D", color=POLICY_COLORS[pol], edgecolor="black", lw=0.6, label=pol)
                dx, dy = LABEL_OFFSETS[pol]
                ax1.annotate(pol, xy=(xv, yv), xytext=(dx, dy), textcoords="offset points",
                             fontsize=8.2, fontweight="bold", color=POLICY_COLORS[pol],
                             bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=POLICY_COLORS[pol], lw=0.7),
                             arrowprops=dict(arrowstyle="-", color=POLICY_COLORS[pol], lw=0.8))
            ax1.set_title("Reuse-Heavy BG (1 MiB x 512 passes, seed 42)", fontsize=10.5, fontweight="bold")
            ax1.set_xlabel("Whole-Job BG Effective Logical Read+Write (GB/s)")
            ax1.set_ylabel("FG p50 Span Latency (ms)")
            ax1.margins(x=0.25, y=0.25); ax1.grid(True, ls="--", alpha=0.35); ax1.legend(fontsize=7.8)
        fig.suptitle("Figure 2: Workload Sensitivity — Capacity Sweep (8 MiB Partial Overlap Flagged) & Reuse-Heavy BG",
                     fontsize=11.5, fontweight="bold", y=1.02)
        plt.tight_layout()
        fig.savefig(fig_dir / "fig2_synthetic_sweep_and_reuse.png", dpi=300, bbox_inches="tight")
        if show_plots: plt.show()
        else: plt.close(fig)

    # --- Figure 3: Write-Pressure Interaction (0%, 25%, 100%, per seed) ---
    if wp_runs:
        wps = sorted({r["meta"].get("write_percent", 100) for r in wp_runs})
        seeds = sorted({r["meta"]["seed"] for r in wp_runs})
        fig, axes = plt.subplots(1, len(seeds), figsize=(6.2 * len(seeds), 4.5), squeeze=False)
        for ax, sd in zip(axes[0], seeds):
            sub = {r["meta"]["write_percent"]: r for r in wp_runs if r["meta"]["seed"] == sd}
            for key in ["FG_SOLO"] + POLICIES:
                xs = [wp for wp in wps if wp in sub]
                ys = [sub[wp][key]["span_p50"] for wp in xs]
                ax.plot(xs, ys, marker="o", ls="--" if key == "FG_SOLO" else "-", lw=1.9,
                        color=POLICY_COLORS[key], label=key)
            ax.set_title(f"Write-Pressure Interaction (seed={sd})", fontsize=10.5, fontweight="bold")
            ax.set_xlabel("Background Bulk Write Percentage (%)")
            ax.set_ylabel("FG p50 GPU Span Latency (ms)")
            ax.set_xticks(wps); ax.grid(True, ls="--", alpha=0.35); ax.legend(fontsize=8)
        fig.suptitle("Figure 3: Write-Pressure Diagnostic — Policy Interaction Across 0%, 25%, 100% Bulk Writes",
                     fontsize=11.5, fontweight="bold", y=1.02)
        plt.tight_layout()
        fig.savefig(fig_dir / "fig3_write_pressure_interaction.png", dpi=300, bbox_inches="tight")
        if show_plots: plt.show()
        else: plt.close(fig)

    # --- Figure 4: Original Embedding-Bag Application Results (runs kept separate) ---
    if emb_runs:
        emb_runs = sorted(emb_runs, key=lambda x: (x["meta"].get("data_seed", 0), x["meta"].get("seed", 0)))
        fig, axes = plt.subplots(1, 2, figsize=(13.2, 4.6))
        labels = ["FG_SOLO"] + POLICIES
        x = np.arange(len(labels))
        w = 0.8 / max(1, len(emb_runs))
        for i, r in enumerate(emb_runs):
            tag = f"s={r['meta']['seed']}, ds={r['meta'].get('data_seed')}"
            axes[0].bar(x + (i - (len(emb_runs)-1)/2)*w, [r[l]["span_p50"] for l in labels],
                        width=w, label=tag, alpha=0.88, edgecolor="black", lw=0.5)
            axes[1].bar(x + (i - (len(emb_runs)-1)/2)*w, [r[l]["span_p95"] for l in labels],
                        width=w, label=tag, alpha=0.88, edgecolor="black", lw=0.5)
        for ax, ttl in zip(axes, ["Embedding-Bag Batch p50 Span Latency", "Embedding-Bag Batch p95 Span Latency"]):
            ax.set_title(ttl, fontsize=10.5, fontweight="bold")
            ax.set_xticks(x); ax.set_xticklabels(labels, rotation=20, ha="right")
            ax.set_ylabel("Batch Kernel GPU Span Latency (ms)"); ax.grid(axis="y", ls="--", alpha=0.35)
        axes[0].legend(title="Separate Runs (seed, data_seed)", fontsize=7.8, title_fontsize=8)
        fig.suptitle("Figure 4: Original Embedding-Bag Sum Application Results (4096x128 Table, 1024x64 Bags)",
                     fontsize=11.5, fontweight="bold", y=1.02)
        plt.tight_layout()
        fig.savefig(fig_dir / "fig4_embedding_application.png", dpi=300, bbox_inches="tight")
        if show_plots: plt.show()
        else: plt.close(fig)

    # --- Figure 5: Head-Start Timing Sensitivity (0 us vs 1000 us kept separate) ---
    if hs_runs:
        delays = sorted({r["meta"].get("requested_fg_delay_us", 0) for r in hs_runs})
        fig, axes = plt.subplots(1, len(delays), figsize=(6.5 * len(delays), 4.6), squeeze=False)
        labels = ["FG_SOLO"] + POLICIES
        x = np.arange(len(labels))
        for ax, dl in zip(axes[0], delays):
            sub = sorted([r for r in hs_runs if r["meta"].get("requested_fg_delay_us") == dl],
                         key=lambda r: (r["meta"].get("data_seed", 0), r["meta"]["seed"]))
            w = 0.75 / max(1, len(sub))
            hs_notes = []
            for i, r in enumerate(sub):
                tag = f"s={r['meta']['seed']} (n={r['DEFAULT']['n']})"
                ax.bar(x + (i - (len(sub)-1)/2)*w, [r[l]["span_p50"] for l in labels],
                       width=w, label=tag, alpha=0.88, edgecolor="black", lw=0.5)
                if r["DEFAULT"]["headstart_us"]:
                    mn, md, mx = r["DEFAULT"]["headstart_us"]
                    hs_notes.append(f"s={r['meta']['seed']} DEFAULT actual headstart: p50={md:.0f} us [{mn:.0f}, {mx:.0f}]")
            ax.set_title(f"Requested FG Delay = {dl} us (Separate Launch Structure)", fontsize=10.5, fontweight="bold")
            ax.set_xticks(x); ax.set_xticklabels(labels, rotation=20, ha="right")
            ax.set_ylabel("Batch Kernel p50 Span Latency (ms)"); ax.grid(axis="y", ls="--", alpha=0.35)
            ax.legend(fontsize=8)
            if hs_notes:
                ax.text(0.02, 0.96, "\n".join(hs_notes), transform=ax.transAxes, va="top", fontsize=7.5,
                        bbox=dict(boxstyle="round,pad=0.25", fc="#f8f9fa", ec="gray", lw=0.7))
        fig.suptitle("Figure 5: Head-Start Timing Sensitivity Control (Measured Head Start Reported Separately)",
                     fontsize=11.5, fontweight="bold", y=1.02)
        plt.tight_layout()
        fig.savefig(fig_dir / "fig5_headstart_timing_sensitivity.png", dpi=300, bbox_inches="tight")
        if show_plots: plt.show()
        else: plt.close(fig)

if __name__ == "__main__":
    root_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
    fig_out = Path(sys.argv[2]) if len(sys.argv) > 2 else root_dir / "figures"
    run_all(root_dir, fig_out, show_plots=True)
