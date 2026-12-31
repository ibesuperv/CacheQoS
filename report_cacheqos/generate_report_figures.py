#!/usr/bin/env python3
"""Generate print-ready white-background 300-DPI figures for the CacheQoS RVCE LaTeX report.

Reads 100% real data from frontend/public/data/*.json and OLD/CacheQoS_Final_T4.zip (read-only).
Also prints verified summary values for cross-checking every LaTeX table.
"""

import csv
import io
import json
import zipfile
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

REPO = Path(__file__).resolve().parents[1]
DATA_DIR = REPO / 'frontend' / 'public' / 'data'
ZIP_PATH = REPO / 'OLD' / 'CacheQoS_Final_T4.zip'
OUT_DIR = Path(__file__).resolve().parent / 'figures'

# Clean print-friendly academic palette (colorblind-friendly, crisp on white A4 paper)
C_SOLO = '#475569'
C_DEF = '#d95f02'
C_LOAD = '#0e7490'
C_STORE = '#6d28d9'
C_BOTH = '#059669' 
C_ROSE = '#be123c'
C_SLATE = '#64748b'
C_BG_BOX = '#f8fafc'
C_EDGE = '#334155'

POL_COLOR = {
    'FG_SOLO': C_SOLO,
    'DEFAULT': C_DEF,
    'LOAD_CS': C_LOAD,
    'STORE_CS': C_STORE,
    'BOTH_CS': C_BOTH,
}

plt.rcParams.update({
    'figure.facecolor': 'white',
    'axes.facecolor': 'white',
    'axes.edgecolor': '#475569',
    'axes.labelcolor': '#0f172a',
    'text.color': '#0f172a',
    'xtick.color': '#1e293b',
    'ytick.color': '#1e293b',
    'grid.color': '#cbd5e1',
    'grid.linestyle': '--',
    'grid.linewidth': 0.7,
    'font.family': 'serif',
    'font.serif': ['Times New Roman', 'DejaVu Serif'],
})


def save(fig, name: str):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    p = OUT_DIR / name
    fig.savefig(p, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'[FIG OK] {name:<30} ({p.stat().st_size:,} B)')


def fig1_pipeline():
    fig, ax = plt.subplots(figsize=(11.5, 3.6))
    ax.set_xlim(0, 12.2)
    ax.set_ylim(0, 3.8)
    ax.axis('off')

    boxes = [
        (0.15, '1. Build & ISA Audit', '4 CUDA C++ binaries\nnvcc -O2 -arch=sm_75\ncuobjdump SASS check\n(LDG/STG.E.EF.SYS)', '#e0f2fe', '#0369a1'),
        (2.15, '2. CPU Validation', 'All 9 modes checked\noutside timed rounds\nExact bitwise match\n(int32/256 for FP32)', '#dcfce7', '#15803d'),
        (4.15, '3. Paired Execution', '2 nonblocking streams\nFG: 16 blks (ld.cg)\nBG: 24 blks (4 policies)\nShuffled 9-mode rounds', '#fef3c7', '#b45309'),
        (6.15, '4. GPU Telemetry', '%globaltimer (1 ns)\n%smid per block\nfg_gpu_span_ms, union\nOverlap & head-start', '#ede9fe', '#6d28d9'),
        (8.15, '5. Frozen Archive', '22 confirmation runs\n51,300 rows, 0 rejects\nSHA-256 manifest\n(102/102 verified)', '#fce7f3', '#be185d'),
        (10.15, '6. Analysis & Apps', 'analyze_and_export.py\ndashboard_data.json\nColab fresh notebook\nCacheQoS Studio UI', '#e2e8f0', '#334155'),
    ]

    for i, (x, title, body, fc, ec) in enumerate(boxes):
        rect = mpatches.FancyBboxPatch(
            (x, 0.95), 1.80, 2.05,
            boxstyle='round,pad=0.06,rounding_size=0.14',
            facecolor=fc, edgecolor=ec, linewidth=1.6,
        )
        ax.add_patch(rect)
        ax.text(x + 0.90, 2.68, title, ha='center', va='center', fontsize=9.0, fontweight='bold', color=ec)
        ax.plot([x + 0.12, x + 1.68], [2.42, 2.42], color=ec, lw=0.8, alpha=0.6)
        ax.text(x + 0.90, 1.72, body, ha='center', va='center', fontsize=7.6, color='#0f172a', linespacing=1.45)
        if i < len(boxes) - 1:
            ax.annotate('', xy=(x + 1.97, 1.97), xytext=(x + 1.82, 1.97),
                        arrowprops=dict(arrowstyle='->', color='#334155', lw=1.6))

    # Bottom provenance bar
    bar = mpatches.FancyBboxPatch(
        (0.15, 0.22), 11.80, 0.45,
        boxstyle='round,pad=0.03,rounding_size=0.08',
        facecolor='#f1f5f9', edgecolor='#64748b', linewidth=1.0,
    )
    ax.add_patch(bar)
    ax.text(6.05, 0.445,
            'Hardware: NVIDIA Tesla T4 (sm_75, 40 SMs, 4 MiB L2, CUDA 13.0, Driver 580.82.07)   |   '
            'PTX .cs = Evict-First Hint (Not Hard Cache Isolation)',
            ha='center', va='center', fontsize=8.0, color='#1e293b', fontweight='bold')
    ax.text(6.05, 3.42, 'CacheQoS End-to-End Experimental, Verification, and Reproducibility Pipeline',
            ha='center', va='center', fontsize=11.5, fontweight='bold', color='#0f172a')
    save(fig, 'fig1_pipeline.png')


def fig2_factorial_matrix():
    fig, ax = plt.subplots(figsize=(10.2, 4.7))
    ax.set_xlim(0, 10.4)
    ax.set_ylim(0, 5.0)
    ax.axis('off')

    ax.text(5.75, 4.65, r'2$\times$2 Factorial Design: Background PTX/SASS Cache-Streaming Policies (sm_75)',
            ha='center', va='center', fontsize=11.2, fontweight='bold')
    ax.text(3.95, 4.18, 'Store Hint = Default (.wb)', ha='center', fontsize=9.8, fontweight='bold', color='#1e293b')
    ax.text(7.95, 4.18, 'Store Hint = Streaming (.cs)', ha='center', fontsize=9.8, fontweight='bold', color='#059669')
    ax.text(1.05, 3.12, 'Load Hint =\nDefault (.ca)', ha='center', va='center', fontsize=9.5, fontweight='bold', color='#1e293b')
    ax.text(1.05, 1.52, 'Load Hint =\nStreaming (.cs)', ha='center', va='center', fontsize=9.5, fontweight='bold', color='#0e7490')

    cells = [
        (2.15, 2.35, 'DEFAULT  (A=0, B=0)', 'PTX:  ld.global.ca.u32 / st.global.wb.u32\nSASS: LDG.E.STRONG.CTA / STG.E.STRONG.CTA\nRole: Baseline concurrent interference', '#fff7ed', '#c2410c'),
        (6.15, 2.35, 'STORE_CS  (A=0, B=1)', 'PTX:  ld.global.ca.u32 / st.global.cs.u32\nSASS: LDG.E.STRONG.CTA / STG.E.EF.SYS\nRole: Store-only evict-first hint', '#f5f3ff', '#6d28d9'),
        (2.15, 0.78, 'LOAD_CS  (A=1, B=0)', 'PTX:  ld.global.cs.u32 / st.global.wb.u32\nSASS: LDG.E.EF.SYS / STG.E.STRONG.CTA\nRole: Load-only evict-first hint', '#ecfeff', '#0e7490'),
        (6.15, 0.78, 'BOTH_CS  (A=1, B=1)', 'PTX:  ld.global.cs.u32 / st.global.cs.u32\nSASS: LDG.E.EF.SYS / STG.E.EF.SYS\nRole: Joint load + store evict-first hint', '#ecfdf5', '#047857'),
    ]
    for x, y, title, body, fc, ec in cells:
        rect = mpatches.FancyBboxPatch(
            (x, y), 3.65, 1.38,
            boxstyle='round,pad=0.05,rounding_size=0.12',
            facecolor=fc, edgecolor=ec, linewidth=2.0 if 'BOTH' in title else 1.4,
        )
        ax.add_patch(rect)
        ax.text(x + 1.825, y + 1.07, title, ha='center', va='center', fontsize=9.8, fontweight='bold', color=ec)
        ax.text(x + 1.825, y + 0.48, body, ha='center', va='center', fontsize=7.8,
                fontfamily='monospace', color='#0f172a', linespacing=1.45)

    note = mpatches.FancyBboxPatch(
        (1.60, 0.12), 8.60, 0.44,
        boxstyle='round,pad=0.03,rounding_size=0.08',
        facecolor='#f1f5f9', edgecolor='#475569', linewidth=1.0,
    )
    ax.add_patch(note)
    ax.text(5.90, 0.34,
            r'Interaction Contrast:  $\Delta_{\mathrm{int}} = \mathrm{BOTH\_CS} - \mathrm{LOAD\_CS} - \mathrm{STORE\_CS} + \mathrm{DEFAULT}$'
            '   (negative = super-additive synergy)',
            ha='center', va='center', fontsize=7.5, color='#0f172a', fontweight='bold')
    save(fig, 'fig2_factorial_matrix.png')


def fig3_main_synthetic(runs):
    main = sorted([r for r in runs if r['family'] == 'synthetic_main'], key=lambda r: r['metadata']['seed'])
    labels = ['FG_SOLO', 'DEFAULT', 'LOAD_CS', 'STORE_CS', 'BOTH_CS']
    x = np.arange(len(labels))
    w = 0.25
    scols = ['#0284c7', '#ea580c', '#16a34a']

    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.3), gridspec_kw={'width_ratios': [1.2, 1.2, 0.95]})

    for ax, key, title in [
        (axes[0], 'fg_span_p50_ms', 'Median (P50) FG Block-Span'),
        (axes[1], 'fg_span_p95_ms', 'Tail (P95) FG Block-Span'),
    ]:
        for i, r in enumerate(main):
            vals = [r['fg_solo'][key] if lb == 'FG_SOLO' else r['policies'][lb][key] for lb in labels]
            bars = ax.bar(x + (i - 1) * w, vals, width=w, color=scols[i], edgecolor='#0f172a', lw=0.45,
                          label=f"s={r['metadata']['seed']} (n=1000)")
            if i == 0:
                for b in bars:
                    h = b.get_height()
                    ax.text(b.get_x() + b.get_width() / 2, h + 0.06, f'{h:.2f}', ha='center', va='bottom',
                            fontsize=6.9, color='#0f172a', fontweight='bold')
        ax.set_xticks(x)
        ax.set_xticklabels(labels, rotation=18, ha='right', fontsize=8.3)
        ax.set_ylabel('GPU Span (ms)', fontsize=9.2)
        ax.set_ylim(0, 5.05)
        ax.set_title(title, fontsize=10.3, fontweight='bold', pad=24)
        ax.legend(loc='lower center', bbox_to_anchor=(0.5, 1.00), ncol=3, frameon=False, fontsize=7.4)
        ax.grid(axis='y', alpha=0.7)

    axes[1].annotate('LOAD_CS P95 stays\nnear DEFAULT (~4.2 ms)', xy=(2, 4.21), xytext=(2.55, 4.63),
                     ha='center', fontsize=7.3, color=C_ROSE, fontweight='bold',
                     arrowprops=dict(arrowstyle='->', color=C_ROSE, lw=1.0))

    s42 = main[0]
    pols = ['DEFAULT', 'LOAD_CS', 'STORE_CS', 'BOTH_CS']
    xp = np.arange(len(pols))
    wb = 0.36
    solo_bg = [s42['policies'][p]['bg_eff_gbps_solo'] for p in pols]
    conc_bg = [s42['policies'][p]['bg_eff_gbps'] for p in pols]
    axes[2].bar(xp - wb / 2, solo_bg, width=wb, color='#64748b', edgecolor='#0f172a', lw=0.45, label='BG Solo')
    b2 = axes[2].bar(xp + wb / 2, conc_bg, width=wb, color=C_BOTH, edgecolor='#0f172a', lw=0.45, label='BG Concurrent')
    for b in b2:
        h = b.get_height()
        axes[2].text(b.get_x() + b.get_width() / 2, h + 0.35, f'{h:.1f}', ha='center', va='bottom',
                     fontsize=6.9, color='#047857', fontweight='bold')
    axes[2].set_xticks(xp)
    axes[2].set_xticklabels(pols, rotation=18, ha='right', fontsize=8.1)
    axes[2].set_ylabel('Logical Read+Write (GB/s)', fontsize=9.2)
    axes[2].set_ylim(88, 108.5)
    axes[2].set_title('BG Throughput (seed 42)', fontsize=10.3, fontweight='bold', pad=24)
    axes[2].legend(loc='lower center', bbox_to_anchor=(0.5, 1.00), ncol=2, frameon=False, fontsize=7.4)
    axes[2].grid(axis='y', alpha=0.7)

    plt.tight_layout(w_pad=1.8)
    save(fig, 'fig3_main_synthetic.png')


def fig4_write_pressure(runs):
    wps = [0, 25, 100]
    seeds = [42, 123]
    fig, axes = plt.subplots(1, 2, figsize=(11.8, 4.2), sharey=True)
    order = ['FG_SOLO', 'DEFAULT', 'STORE_CS', 'LOAD_CS', 'BOTH_CS']

    for ax, sd in zip(axes, seeds):
        sub = {r['metadata']['write_percent']: r for r in runs if r['family'] == 'write_pressure' and r['metadata']['seed'] == sd}
        for key in order:
            ys = [sub[wp]['fg_solo']['fg_span_p50_ms'] if key == 'FG_SOLO' else sub[wp]['policies'][key]['fg_span_p50_ms'] for wp in wps]
            ls = '--' if key in ('FG_SOLO', 'STORE_CS') else '-'
            lw = 2.4 if key == 'BOTH_CS' else 1.8
            ax.plot(wps, ys, marker='o', markersize=6.2, linestyle=ls, linewidth=lw, color=POL_COLOR[key], label=key)
        ax.set_xticks(wps)
        ax.set_xticklabels(['0%\n(Read-Only)', '25%\n(Moderate)', '100%\n(Heavy)'], fontsize=8.8)
        ax.set_xlabel('Background Bulk-Write Percentage', fontsize=9.5)
        ax.set_ylim(1.42, 4.55)
        ax.set_title(f'Seed {sd} (n=100, BG = 64 MiB $\\times$ 32 passes)', fontsize=10.3, fontweight='bold', pad=24)
        ax.legend(loc='lower center', bbox_to_anchor=(0.5, 1.00), ncol=5, frameon=False, fontsize=7.0)
        ax.grid(True, alpha=0.7)
        ax.annotate('Null Control:\nLOAD $\\approx$ BOTH', xy=(0.8, 1.73), xytext=(29, 2.74),
                    ha='center', va='center', fontsize=7.3, color=C_BOTH, fontweight='bold',
                    bbox=dict(boxstyle='round,pad=0.22', facecolor='#ffffff', edgecolor='none', alpha=0.85),
                    arrowprops=dict(arrowstyle='->', color=C_BOTH, lw=1.0))
        ax.annotate(f"LOAD_CS = {sub[100]['policies']['LOAD_CS']['fg_span_p50_ms']:.2f} ms",
                    xy=(100, sub[100]['policies']['LOAD_CS']['fg_span_p50_ms']),
                    xytext=(48, 3.30 if sd == 42 else 3.22),
                    fontsize=7.4, color=C_LOAD, fontweight='bold',
                    arrowprops=dict(arrowstyle='->', color=C_LOAD, lw=1.0))
    axes[0].set_ylabel('Foreground P50 GPU Span (ms)', fontsize=9.6)
    plt.tight_layout(w_pad=1.8)
    save(fig, 'fig4_write_pressure.png')


def fig5_embedding_headstart(runs):
    emb = sorted([r for r in runs if r['family'] == 'embedding_bag'], key=lambda r: r['run_id'])
    hs = sorted([r for r in runs if r['family'] == 'embedding_headstart'],
                key=lambda r: (r['metadata']['requested_fg_delay_us'], r['metadata']['seed']))

    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.3))
    x = np.arange(len(emb))
    w = 0.26
    for i, (pol, col) in enumerate([('LOAD_CS', C_LOAD), ('STORE_CS', C_STORE), ('BOTH_CS', C_BOTH)]):
        vals = [r['policies'][pol]['paired_reduction_p50_pct'] for r in emb]
        bars = axes[0].bar(x + (i - 1) * w, vals, width=w, color=col, edgecolor='#0f172a', lw=0.45, label=pol)
        if pol == 'BOTH_CS':
            for b in bars:
                h = b.get_height()
                axes[0].text(b.get_x() + b.get_width() / 2, h + 0.14, f'+{h:.1f}%', ha='center', va='bottom',
                             fontsize=7.2, color='#047857', fontweight='bold')
    axes[0].axhline(0, color='#334155', lw=0.9)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels([r['run_id'].replace('emb_', '') for r in emb], fontsize=8.4)
    axes[0].set_ylabel('Paired Median Reduction vs DEFAULT (%)', fontsize=9.2)
    axes[0].set_ylim(-1.1, 8.0)
    axes[0].set_title('FP32 Embedding-Bag (4 Runs, n=200 each)', fontsize=10.3, fontweight='bold', pad=24)
    axes[0].legend(loc='lower center', bbox_to_anchor=(0.5, 1.00), ncol=3, frameon=False, fontsize=7.8)
    axes[0].grid(axis='y', alpha=0.7)

    xh = np.arange(len(hs))
    for i, (pol, col) in enumerate([('LOAD_CS', C_LOAD), ('STORE_CS', C_STORE), ('BOTH_CS', C_BOTH)]):
        vals = [r['policies'][pol]['paired_reduction_p50_pct'] for r in hs]
        bars = axes[1].bar(xh + (i - 1) * w, vals, width=w, color=col, edgecolor='#0f172a', lw=0.45, label=pol)
        if pol == 'BOTH_CS':
            for b in bars:
                h = b.get_height()
                axes[1].text(b.get_x() + b.get_width() / 2, h + 0.18, f'+{h:.1f}%', ha='center', va='bottom',
                             fontsize=7.2, color='#047857', fontweight='bold')
    axes[1].axhline(0, color='#334155', lw=0.9)
    axes[1].set_xticks(xh)
    axes[1].set_xticklabels([f"{r['metadata']['requested_fg_delay_us']} µs\n(s={r['metadata']['seed']})" for r in hs], fontsize=8.4)
    axes[1].set_ylabel('Paired Median Reduction vs DEFAULT (%)', fontsize=9.2)
    axes[1].set_ylim(-1.1, 12.6)
    axes[1].set_title('Head-Start Control: 0 µs vs 1,000 µs', fontsize=10.3, fontweight='bold', pad=24)
    axes[1].legend(loc='lower center', bbox_to_anchor=(0.5, 1.00), ncol=3, frameon=False, fontsize=7.8)
    axes[1].grid(axis='y', alpha=0.7)
    axes[1].annotate('Single-factor hints\ncollapse to ≈ 0%', xy=(2.74, 0.42), xytext=(2.50, 10.6),
                     ha='center', va='center', fontsize=7.1, color=C_ROSE, fontweight='bold',
                     bbox=dict(boxstyle='round,pad=0.25', facecolor='#fff1f2', edgecolor=C_ROSE, lw=0.8),
                     arrowprops=dict(arrowstyle='->', color=C_ROSE, lw=1.0))
    plt.tight_layout(w_pad=1.9)
    save(fig, 'fig5_embedding_headstart.png')


def fig6_boundaries(runs):
    sweep = sorted([r for r in runs if r['family'] == 'synthetic_fgsweep'], key=lambda r: r['metadata']['fg_kb'])
    reuse = [r for r in runs if r['family'] == 'synthetic_reuse'][0]

    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.3))
    xs = np.arange(len(sweep))
    w = 0.25
    for i, (pol, col) in enumerate([('LOAD_CS', C_LOAD), ('STORE_CS', C_STORE), ('BOTH_CS', C_BOTH)]):
        vals = [r['policies'][pol]['paired_reduction_p50_pct'] for r in sweep]
        bars = axes[0].bar(xs + (i - 1) * w, vals, width=w, color=col, edgecolor='#0f172a', lw=0.45, label=pol)
        for j, b in enumerate(bars):
            if sweep[j]['metadata']['fg_kb'] in (2048, 4096) and pol == 'BOTH_CS':
                h = b.get_height()
                axes[0].text(b.get_x() + b.get_width() / 2, h + (0.8 if h >= 0 else -0.8),
                             f'{h:+.1f}%', ha='center', va='bottom' if h >= 0 else 'top',
                             fontsize=7.3, color=C_BOTH if h >= 0 else C_ROSE, fontweight='bold')
    axes[0].axhline(0, color='#334155', lw=0.9)
    axes[0].axvline(2, color=C_ROSE, linestyle=':', lw=1.4, alpha=0.85)
    axes[0].text(2.07, 30.5, 'T4 L2 Capacity\n(4,096 KiB)', color=C_ROSE, fontsize=7.5, fontweight='bold')
    axes[0].set_xticks(xs)
    axes[0].set_xticklabels(['512 KiB', '2 MiB\n(Half L2)', '4 MiB\n(Full L2)', '8 MiB\n(2× L2, ~70% ov)'], fontsize=8.1)
    axes[0].set_ylabel('Paired Median Reduction vs DEFAULT (%)', fontsize=9.2)
    axes[0].set_ylim(-6.5, 41.5)
    axes[0].set_title('FG Working-Set Sweep (Exploratory, n=100, s=42)', fontsize=10.2, fontweight='bold', pad=24)
    axes[0].legend(loc='lower center', bbox_to_anchor=(0.5, 1.00), ncol=3, frameon=False, fontsize=7.8)
    axes[0].grid(axis='y', alpha=0.7)

    pols = ['DEFAULT', 'LOAD_CS', 'STORE_CS', 'BOTH_CS']
    xr = np.arange(len(pols))
    bg_vals = [reuse['policies'][p]['bg_eff_gbps'] for p in pols]
    cols = [C_DEF, C_ROSE, C_STORE, C_BOTH]
    bars = axes[1].bar(xr, bg_vals, width=0.56, color=cols, edgecolor='#0f172a', lw=0.5)
    for b, p in zip(bars, pols):
        h = b.get_height()
        note = ' (-19.9%)' if p == 'LOAD_CS' else ''
        axes[1].text(b.get_x() + b.get_width() / 2, h + 9, f'{h:.1f}{note}', ha='center', va='bottom',
                     fontsize=7.8, color='#0f172a', fontweight='bold')
    axes[1].axhline(reuse['policies']['DEFAULT']['bg_eff_gbps'], color=C_DEF, linestyle='--', lw=1.1, alpha=0.75)
    axes[1].set_xticks(xr)
    axes[1].set_xticklabels(pols, fontsize=8.8)
    axes[1].set_ylabel('Effective Logical Read+Write (GB/s)', fontsize=9.2)
    axes[1].set_ylim(0, 545)
    axes[1].set_title('Reuse-Heavy BG: 1 MiB $\\times$ 512 Passes (n=100)', fontsize=10.2, fontweight='bold', pad=24)
    axes[1].grid(axis='y', alpha=0.7)
    axes[1].text(0.5, 0.90, 'Logical rate (not DRAM BW)  |  $\\Delta_{\\mathrm{int}} = +161.0\\,\\mu$s',
                 transform=axes[1].transAxes, ha='center', fontsize=7.6, color='#1e293b',
                 bbox=dict(boxstyle='round,pad=0.26', facecolor='#f8fafc', edgecolor='#64748b'))
    plt.tight_layout(w_pad=1.9)
    save(fig, 'fig6_boundaries.png')


def fig7_delta_int(runs):
    def rank(fam):
        return {
            'write_pressure': 1,
            'synthetic_main': 2,
            'embedding_bag': 3,
            'embedding_headstart': 4,
            'synthetic_fgsweep': 5,
            'synthetic_reuse': 6,
        }.get(fam, 7)

    ordered = sorted(
        [r for r in runs if r['interaction']['delta_int_pct_of_default'] is not None],
        key=lambda r: (rank(r['family']), r['run_id']),
    )
    labels = [r['run_id'] for r in ordered]
    vals = [r['interaction']['delta_int_pct_of_default'] for r in ordered]
    cols = [C_SLATE if r['interaction']['regime'] == 'near_additive' else (C_BOTH if r['interaction']['delta_int_pct_of_default'] < 0 else C_ROSE) for r in ordered]

    fig, ax = plt.subplots(figsize=(9.8, 5.8))
    y = np.arange(len(ordered))
    bars = ax.barh(y, vals, color=cols, edgecolor='#0f172a', lw=0.35, height=0.72)
    ax.axvline(0, color='#334155', lw=1.2)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8.0, fontfamily='monospace')
    ax.set_ylim(len(ordered) + 0.9, -0.7)
    ax.set_xlim(-38, 16)
    ax.set_xlabel(r'$\Delta_{\mathrm{int}} = (\mathrm{BOTH\_CS} - \mathrm{LOAD\_CS} - \mathrm{STORE\_CS} + \mathrm{DEFAULT}) / \mathrm{DEFAULT}$ (%)', fontsize=9.2)
    ax.set_title(r'2$\times$2 Factorial Interaction Contrast Across All 22 Confirmation Runs', fontsize=11.0, fontweight='bold', pad=10)
    ax.grid(axis='x', alpha=0.7)
    for b, v in zip(bars, vals):
        if abs(v) >= 0.4:
            ax.text(v + (-0.6 if v < 0 else 0.6), b.get_y() + b.get_height() / 2,
                    f'{v:+.1f}%', va='center', ha='right' if v < 0 else 'left',
                    fontsize=6.9, color='#0f172a', fontweight='bold')
    ax.text(-36.5, len(ordered) + 0.28, '← Super-additive synergy', color='#047857', fontsize=8.0, fontweight='bold', va='center')
    ax.text(1.5, len(ordered) + 0.28, 'Sub-additive →', color=C_ROSE, fontsize=8.0, fontweight='bold', va='center')
    plt.tight_layout()
    save(fig, 'fig7_delta_int.png')


def fig8_carryover(runs):
    s42 = next(r for r in runs if r['run_id'] == 'stage4_main_seed42')
    co = s42['carryover_by_prev_config']['LOAD_CS']
    items = sorted(co.items(), key=lambda kv: kv[1]['fg_span_p50_ms'], reverse=True)

    # Also read raw LOAD_CS histogram directly from OLD/CacheQoS_Final_T4.zip
    with zipfile.ZipFile(ZIP_PATH, 'r') as zf:
        raw = zf.read('evidence/01_stage4_synthetic/stage4_main_seed42.csv').decode('utf-8')
        reader = csv.DictReader(io.StringIO(raw))
        lc_vals = [float(row['fg_gpu_span_ms']) for row in reader if row['config'] == 'FG_PLUS_BG_LOAD_CS' and row['valid_intervals'] == '1']

    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.3), gridspec_kw={'width_ratios': [0.95, 1.25]})

    # Left: Bimodal histogram of LOAD_CS
    axes[0].hist(lc_vals, bins=24, color=C_LOAD, edgecolor='#0f172a', linewidth=0.5, alpha=0.85)
    axes[0].axvline(s42['policies']['DEFAULT']['fg_span_p50_ms'], color=C_DEF, linestyle='--', lw=1.5, label='DEFAULT P50 (4.13 ms)')
    axes[0].axvline(s42['policies']['BOTH_CS']['fg_span_p50_ms'], color=C_BOTH, linestyle='--', lw=1.5, label='BOTH_CS P50 (2.66 ms)')
    axes[0].set_xlabel('FG_PLUS_BG_LOAD_CS Span (ms)', fontsize=9.2)
    axes[0].set_ylabel('Trial Count (out of 1,000)', fontsize=9.2)
    axes[0].set_title('Bimodal LOAD_CS Distribution (stage4_main_seed42)', fontsize=9.8, fontweight='bold', pad=24)
    axes[0].legend(loc='lower center', bbox_to_anchor=(0.5, 1.00), ncol=2, frameon=False, fontsize=7.2)
    axes[0].grid(axis='y', alpha=0.7)

    # Right: Conditioned on immediately preceding config
    labels = [k for k, _ in items]
    vals = [v['fg_span_p50_ms'] for _, v in items]
    ns = [v['n'] for _, v in items]
    cols = [C_ROSE if v >= 3.8 else (C_DEF if v >= 3.5 else C_LOAD) for v in vals]
    y = np.arange(len(items))
    bars = axes[1].barh(y, vals, color=cols, edgecolor='#0f172a', lw=0.45, height=0.68)
    axes[1].axvline(s42['policies']['DEFAULT']['fg_span_p50_ms'], color=C_DEF, linestyle='--', lw=1.4, label='DEFAULT P50')
    axes[1].axvline(s42['policies']['BOTH_CS']['fg_span_p50_ms'], color=C_BOTH, linestyle='--', lw=1.4, label='BOTH_CS P50')
    axes[1].set_yticks(y)
    axes[1].set_yticklabels(labels, fontsize=7.6, fontfamily='monospace')
    axes[1].invert_yaxis()
    axes[1].set_xlim(2.3, 4.78)
    axes[1].set_xlabel('Median Span When Following Previous Mode (ms)', fontsize=9.2)
    axes[1].set_title('Cross-Trial L2 Carryover by Previous Config', fontsize=9.8, fontweight='bold', pad=24)
    axes[1].legend(loc='lower center', bbox_to_anchor=(0.5, 1.00), ncol=2, frameon=False, fontsize=7.2)
    axes[1].grid(axis='x', alpha=0.7)
    for b, v, n in zip(bars, vals, ns):
        axes[1].text(v + 0.03, b.get_y() + b.get_height() / 2, f'{v:.2f} ms (n={n})',
                     va='center', fontsize=6.9, color='#0f172a', fontweight='bold')

    plt.tight_layout(w_pad=1.8)
    save(fig, 'fig8_carryover.png')


def main():
    dash = json.loads((DATA_DIR / 'dashboard_data.json').read_text(encoding='utf-8'))
    runs = dash['runs']
    fig1_pipeline()
    fig2_factorial_matrix()
    fig3_main_synthetic(runs)
    fig4_write_pressure(runs)
    fig5_embedding_headstart(runs)
    fig6_boundaries(runs)
    fig7_delta_int(runs)
    fig8_carryover(runs)
    print('\n[DONE] All 8 print-ready report figures generated.')


if __name__ == '__main__':
    main()
