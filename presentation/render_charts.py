#!/usr/bin/env python3
"""Render crisp dark-mode Matplotlib charts (PNG, 220 DPI) straight from frontend/public/data/*.json."""

import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

REPO = Path(__file__).resolve().parents[1]
DATA_DIR = REPO / 'frontend' / 'public' / 'data'
OUT_DIR = Path(__file__).resolve().parent / 'charts'

BG = '#0b1220'
PANEL = '#0f172a'
GRID = '#1e293b'
TEXT = '#e2e8f0'
MUTED = '#94a3b8'
CYAN = '#22d3ee'
EMERALD = '#34d399'
AMBER = '#f59e0b'
VIOLET = '#a78bfa'
ROSE = '#fb7185'
SLATE = '#94a3b8'

POL_COLOR = {
    'FG_SOLO': SLATE,
    'DEFAULT': AMBER,
    'LOAD_CS': CYAN,
    'STORE_CS': VIOLET,
    'BOTH_CS': EMERALD,
}

plt.rcParams.update({
    'figure.facecolor': BG,
    'axes.facecolor': PANEL,
    'axes.edgecolor': '#334155',
    'axes.labelcolor': TEXT,
    'text.color': TEXT,
    'xtick.color': MUTED,
    'ytick.color': MUTED,
    'grid.color': GRID,
    'grid.linestyle': '--',
    'grid.linewidth': 0.8,
    'font.family': 'sans-serif',
    'font.sans-serif': ['Segoe UI', 'DejaVu Sans'],
})


def save(fig, name: str):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    p = OUT_DIR / name
    fig.savefig(p, dpi=200, bbox_inches='tight', facecolor=BG)
    plt.close(fig)
    print(f'[CHART OK] {name} ({p.stat().st_size:,} B)')


def chart_main_results(runs):
    main = sorted([r for r in runs if r['family'] == 'synthetic_main'], key=lambda r: r['metadata']['seed'])
    labels = ['FG_SOLO', 'DEFAULT', 'LOAD_CS', 'STORE_CS', 'BOTH_CS']
    x = np.arange(len(labels))
    w = 0.25
    scols = [CYAN, EMERALD, VIOLET]

    fig, axes = plt.subplots(1, 3, figsize=(16.5, 5.1), gridspec_kw={'width_ratios': [1.2, 1.2, 0.95]})

    for ax, key, title in [
        (axes[0], 'fg_span_p50_ms', 'Median (P50) FG Block-Span'),
        (axes[1], 'fg_span_p95_ms', 'Tail (P95) FG Block-Span'),
    ]:
        for i, r in enumerate(main):
            vals = [
                r['fg_solo'][key] if lb == 'FG_SOLO' else r['policies'][lb][key]
                for lb in labels
            ]
            bars = ax.bar(x + (i - 1) * w, vals, width=w, color=scols[i], edgecolor='#020617', lw=0.6,
                          label=f"seed {r['metadata']['seed']} (n=1000)")
            if i == 0:
                for b in bars:
                    h = b.get_height()
                    ax.text(b.get_x() + b.get_width() / 2, h + 0.06, f'{h:.2f}', ha='center', va='bottom',
                            fontsize=8, color=TEXT, fontweight='bold')
        ax.set_xticks(x)
        ax.set_xticklabels(labels, rotation=16, ha='right', fontsize=9.5)
        ax.set_ylabel('GPU Span (ms)', fontsize=10.5)
        ax.set_ylim(0, 4.95)
        ax.set_title(title, fontsize=12, fontweight='bold', pad=28)
        ax.legend(loc='lower center', bbox_to_anchor=(0.5, 1.01), ncol=3, frameon=False, fontsize=8.5)
        ax.grid(axis='y', alpha=0.65)

    # Annotate P95 tail insight
    axes[1].annotate('LOAD_CS P95 stays\nglued to DEFAULT!', xy=(2, 4.21), xytext=(2.5, 4.58),
                     ha='center', fontsize=8.5, color=ROSE, fontweight='bold',
                     arrowprops=dict(arrowstyle='->', color=ROSE, lw=1.2))

    # Panel 3: BG Concurrent vs Solo (seed 42)
    s42 = main[0]
    pols = ['DEFAULT', 'LOAD_CS', 'STORE_CS', 'BOTH_CS']
    xp = np.arange(len(pols))
    wb = 0.36
    solo_bg = [s42['policies'][p]['bg_eff_gbps_solo'] for p in pols]
    conc_bg = [s42['policies'][p]['bg_eff_gbps'] for p in pols]
    b1 = axes[2].bar(xp - wb / 2, solo_bg, width=wb, color='#475569', edgecolor='#020617', lw=0.6, label='BG Solo')
    b2 = axes[2].bar(xp + wb / 2, conc_bg, width=wb, color=EMERALD, edgecolor='#020617', lw=0.6, label='BG Concurrent')
    for b in b2:
        h = b.get_height()
        axes[2].text(b.get_x() + b.get_width() / 2, h + 0.4, f'{h:.1f}', ha='center', va='bottom',
                     fontsize=7.8, color=EMERALD, fontweight='bold')
    axes[2].set_xticks(xp)
    axes[2].set_xticklabels(pols, rotation=16, ha='right', fontsize=9)
    axes[2].set_ylabel('Logical Read+Write (GB/s)', fontsize=10.5)
    axes[2].set_ylim(88, 108.5)
    axes[2].set_title('BG Throughput (seed 42)', fontsize=12, fontweight='bold', pad=28)
    axes[2].legend(loc='lower center', bbox_to_anchor=(0.5, 1.01), ncol=2, frameon=False, fontsize=8.5)
    axes[2].grid(axis='y', alpha=0.65)

    plt.tight_layout(w_pad=2.2)
    save(fig, '09_main_results.png')


def chart_write_pressure(runs):
    wps = [0, 25, 100]
    seeds = [42, 123]
    fig, axes = plt.subplots(1, 2, figsize=(15.5, 5.2), sharey=True)
    order = ['FG_SOLO', 'DEFAULT', 'STORE_CS', 'LOAD_CS', 'BOTH_CS']

    for ax, sd in zip(axes, seeds):
        sub = {r['metadata']['write_percent']: r for r in runs if r['family'] == 'write_pressure' and r['metadata']['seed'] == sd}
        for key in order:
            ys = [
                sub[wp]['fg_solo']['fg_span_p50_ms'] if key == 'FG_SOLO' else sub[wp]['policies'][key]['fg_span_p50_ms']
                for wp in wps
            ]
            ls = '--' if key in ('FG_SOLO', 'STORE_CS') else '-'
            lw = 2.8 if key == 'BOTH_CS' else 2.2
            ax.plot(wps, ys, marker='o', markersize=7.5, linestyle=ls, linewidth=lw, color=POL_COLOR[key], label=key)
        ax.set_xticks(wps)
        ax.set_xticklabels(['0%\n(Read-Only)', '25%\n(Moderate)', '100%\n(Heavy)'], fontsize=10)
        ax.set_xlabel('Background Bulk-Write Percentage', fontsize=10.5)
        ax.set_ylim(1.42, 4.55)
        ax.set_title(f'Write-Pressure Sweep — Seed {sd} (n=100, BG 64 MiB×32)', fontsize=12, fontweight='bold', pad=28)
        ax.legend(loc='lower center', bbox_to_anchor=(0.5, 1.01), ncol=5, frameon=False, fontsize=8.3)
        ax.grid(True, alpha=0.65)
        ax.annotate('Null Control:\nLOAD ≈ BOTH', xy=(0, 1.69), xytext=(6, 2.90),
                    fontsize=8.3, color=EMERALD, fontweight='bold',
                    arrowprops=dict(arrowstyle='->', color=EMERALD, lw=1.1))
        ax.annotate(f"LOAD_CS = {sub[100]['policies']['LOAD_CS']['fg_span_p50_ms']:.2f} ms",
                    xy=(100, sub[100]['policies']['LOAD_CS']['fg_span_p50_ms']),
                    xytext=(50, 3.30 if sd == 42 else 3.22),
                    fontsize=8.5, color=CYAN, fontweight='bold',
                    arrowprops=dict(arrowstyle='->', color=CYAN, lw=1.1))
    axes[0].set_ylabel('Foreground P50 GPU Span (ms)', fontsize=11)
    plt.tight_layout(w_pad=2.4)
    save(fig, '10_write_pressure.png')


def chart_embedding(runs):
    emb = sorted([r for r in runs if r['family'] == 'embedding_bag'], key=lambda r: r['run_id'])
    hs = sorted(
        [r for r in runs if r['family'] == 'embedding_headstart'],
        key=lambda r: (r['metadata']['requested_fg_delay_us'], r['metadata']['seed']),
    )

    fig, axes = plt.subplots(1, 2, figsize=(15.8, 5.2))

    # Left: 4 Embedding-Bag runs paired reduction %
    x = np.arange(len(emb))
    w = 0.26
    for i, (pol, col) in enumerate([('LOAD_CS', CYAN), ('STORE_CS', VIOLET), ('BOTH_CS', EMERALD)]):
        vals = [r['policies'][pol]['paired_reduction_p50_pct'] for r in emb]
        bars = axes[0].bar(x + (i - 1) * w, vals, width=w, color=col, edgecolor='#020617', lw=0.6, label=pol)
        if pol == 'BOTH_CS':
            for b in bars:
                h = b.get_height()
                axes[0].text(b.get_x() + b.get_width() / 2, h + 0.16, f'+{h:.1f}%', ha='center', va='bottom',
                             fontsize=8.2, color=EMERALD, fontweight='bold')
    axes[0].axhline(0, color='#64748b', lw=1)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels([r['run_id'].replace('emb_', '') for r in emb], fontsize=9.5)
    axes[0].set_ylabel('Paired Median Reduction vs DEFAULT (%)', fontsize=10.5)
    axes[0].set_ylim(-1.2, 8.0)
    axes[0].set_title('FP32 Embedding-Bag (4 Runs, n=200 each)', fontsize=12, fontweight='bold', pad=28)
    axes[0].legend(loc='lower center', bbox_to_anchor=(0.5, 1.01), ncol=3, frameon=False, fontsize=9)
    axes[0].grid(axis='y', alpha=0.65)

    # Right: Head-start 0 us vs 1000 us
    xh = np.arange(len(hs))
    for i, (pol, col) in enumerate([('LOAD_CS', CYAN), ('STORE_CS', VIOLET), ('BOTH_CS', EMERALD)]):
        vals = [r['policies'][pol]['paired_reduction_p50_pct'] for r in hs]
        bars = axes[1].bar(xh + (i - 1) * w, vals, width=w, color=col, edgecolor='#020617', lw=0.6, label=pol)
        if pol == 'BOTH_CS':
            for b in bars:
                h = b.get_height()
                axes[1].text(b.get_x() + b.get_width() / 2, h + 0.2, f'+{h:.1f}%', ha='center', va='bottom',
                             fontsize=8.2, color=EMERALD, fontweight='bold')
    axes[1].axhline(0, color='#64748b', lw=1)
    axes[1].set_xticks(xh)
    axes[1].set_xticklabels([f"{r['metadata']['requested_fg_delay_us']} µs\n(s={r['metadata']['seed']})" for r in hs], fontsize=9.5)
    axes[1].set_ylabel('Paired Median Reduction vs DEFAULT (%)', fontsize=10.5)
    axes[1].set_ylim(-1.2, 12.6)
    axes[1].set_title('Head-Start Control: 0 µs vs 1,000 µs', fontsize=12, fontweight='bold', pad=28)
    axes[1].legend(loc='lower center', bbox_to_anchor=(0.5, 1.01), ncol=3, frameon=False, fontsize=9)
    axes[1].grid(axis='y', alpha=0.65)
    axes[1].annotate('Single-factor hints collapse to ≈ 0%', xy=(2.74, 0.42), xytext=(2.50, 10.7),
                     ha='center', fontsize=8.4, color=ROSE, fontweight='bold',
                     bbox=dict(boxstyle='round,pad=0.3', facecolor='#020617', edgecolor=ROSE, lw=1.0),
                     arrowprops=dict(arrowstyle='->', color=ROSE, lw=1.2))

    plt.tight_layout(w_pad=2.4)
    save(fig, '11_embedding_headstart.png')


def chart_boundaries(runs):
    sweep = sorted([r for r in runs if r['family'] == 'synthetic_fgsweep'], key=lambda r: r['metadata']['fg_kb'])
    reuse = [r for r in runs if r['family'] == 'synthetic_reuse'][0]

    fig, axes = plt.subplots(1, 2, figsize=(15.8, 5.2))

    # Left: FG Working-set sweep (plot % reduction so 4 MiB regression pops!)
    xs = np.arange(len(sweep))
    w = 0.25
    for i, (pol, col) in enumerate([('LOAD_CS', CYAN), ('STORE_CS', VIOLET), ('BOTH_CS', EMERALD)]):
        vals = [r['policies'][pol]['paired_reduction_p50_pct'] for r in sweep]
        bars = axes[0].bar(xs + (i - 1) * w, vals, width=w, color=col, edgecolor='#020617', lw=0.6, label=pol)
        for j, b in enumerate(bars):
            if sweep[j]['metadata']['fg_kb'] in (2048, 4096) and pol == 'BOTH_CS':
                h = b.get_height()
                va = 'bottom' if h >= 0 else 'top'
                off = 0.8 if h >= 0 else -0.8
                axes[0].text(b.get_x() + b.get_width() / 2, h + off, f'{h:+.1f}%', ha='center', va=va,
                             fontsize=8.3, color=EMERALD if h >= 0 else ROSE, fontweight='bold')
    axes[0].axhline(0, color='#94a3b8', lw=1.1)
    axes[0].axvline(2, color=ROSE, linestyle=':', lw=1.6, alpha=0.8)
    axes[0].text(2.06, 31, 'T4 L2 Capacity\n(4,096 KiB)', color=ROSE, fontsize=8.5, fontweight='bold')
    axes[0].set_xticks(xs)
    axes[0].set_xticklabels(['512 KiB', '2 MiB\n(Half L2)', '4 MiB\n(Full L2)', '8 MiB\n(2× L2, ~70% ov)'], fontsize=9.2)
    axes[0].set_ylabel('Paired Median Reduction vs DEFAULT (%)', fontsize=10.5)
    axes[0].set_ylim(-6.5, 41)
    axes[0].set_title('FG Size Sweep (Exploratory, n=100, seed 42)', fontsize=12, fontweight='bold', pad=28)
    axes[0].legend(loc='lower center', bbox_to_anchor=(0.5, 1.01), ncol=3, frameon=False, fontsize=9)
    axes[0].grid(axis='y', alpha=0.65)

    # Right: Reuse-Heavy 1 MiB BG throughput bars
    pols = ['DEFAULT', 'LOAD_CS', 'STORE_CS', 'BOTH_CS']
    xr = np.arange(len(pols))
    bg_vals = [reuse['policies'][p]['bg_eff_gbps'] for p in pols]
    cols = [AMBER, ROSE, VIOLET, EMERALD]
    bars = axes[1].bar(xr, bg_vals, width=0.58, color=cols, edgecolor='#020617', lw=0.7)
    for b, p in zip(bars, pols):
        h = b.get_height()
        note = ' (−19.9%)' if p == 'LOAD_CS' else ''
        axes[1].text(b.get_x() + b.get_width() / 2, h + 8, f'{h:.1f} GB/s{note}', ha='center', va='bottom',
                     fontsize=9, color=TEXT, fontweight='bold')
    axes[1].axhline(reuse['policies']['DEFAULT']['bg_eff_gbps'], color=AMBER, linestyle='--', lw=1.2, alpha=0.7)
    axes[1].set_xticks(xr)
    axes[1].set_xticklabels(pols, fontsize=10)
    axes[1].set_ylabel('Effective Logical Read+Write (GB/s)', fontsize=10.5)
    axes[1].set_ylim(0, 540)
    axes[1].set_title('Reuse-Heavy BG: 1 MiB × 512 Passes (n=100)', fontsize=12, fontweight='bold', pad=28)
    axes[1].grid(axis='y', alpha=0.65)
    axes[1].text(0.5, 0.90, 'Not DRAM BW — L2-resident logical rate (Δ_int = +161 µs)',
                 transform=axes[1].transAxes, ha='center', fontsize=8.5, color=MUTED,
                 bbox=dict(boxstyle='round,pad=0.3', facecolor='#020617', edgecolor='#334155'))

    plt.tight_layout(w_pad=2.4)
    save(fig, '12_boundaries.png')


def chart_delta_int(runs):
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
    cols = [
        SLATE if r['interaction']['regime'] == 'near_additive'
        else (EMERALD if r['interaction']['delta_int_pct_of_default'] < 0 else ROSE)
        for r in ordered
    ]

    fig, ax = plt.subplots(figsize=(10.2, 6.2))
    y = np.arange(len(ordered))
    bars = ax.barh(y, vals, color=cols, edgecolor='#020617', lw=0.4, height=0.72)
    ax.axvline(0, color='#94a3b8', lw=1.3)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8.6, fontfamily='Consolas')
    ax.invert_yaxis()
    ax.set_xlabel('Δ_int = (BOTH_CS − LOAD_CS − STORE_CS + DEFAULT) / DEFAULT (%)', fontsize=10)
    ax.set_xlim(-38, 16)
    ax.set_title('2×2 Interaction Contrast Across All 22 Confirmation Runs', fontsize=12, fontweight='bold', pad=12)
    ax.grid(axis='x', alpha=0.6)
    for b, v in zip(bars, vals):
        if abs(v) >= 0.4:
            ha = 'right' if v < 0 else 'left'
            dx = -0.6 if v < 0 else 0.6
            ax.text(v + dx, b.get_y() + b.get_height() / 2, f'{v:+.1f}%', va='center', ha=ha,
                    fontsize=7.3, color=TEXT, fontweight='bold')
    ax.set_ylim(len(ordered) + 0.9, -0.7)
    ax.text(-36.5, len(ordered) + 0.25, '← Super-additive synergy', color=EMERALD, fontsize=8.6, fontweight='bold', va='center')
    ax.text(1.5, len(ordered) + 0.25, 'Sub-additive →', color=ROSE, fontsize=8.6, fontweight='bold', va='center')
    plt.tight_layout()
    save(fig, '13_delta_int_all22.png')


def chart_carryover(runs):
    s42 = next(r for r in runs if r['run_id'] == 'stage4_main_seed42')
    co = s42['carryover_by_prev_config']['LOAD_CS']
    # Sort by p50 descending
    items = sorted(co.items(), key=lambda kv: kv[1]['fg_span_p50_ms'], reverse=True)
    labels = [k for k, _ in items]
    vals = [v['fg_span_p50_ms'] for _, v in items]
    ns = [v['n'] for _, v in items]
    cols = [ROSE if v >= 3.8 else (AMBER if v >= 3.5 else CYAN) for v in vals]

    fig, ax = plt.subplots(figsize=(7.6, 5.2))
    y = np.arange(len(items))
    bars = ax.barh(y, vals, color=cols, edgecolor='#020617', lw=0.5, height=0.66)
    ax.axvline(s42['policies']['DEFAULT']['fg_span_p50_ms'], color=AMBER, linestyle='--', lw=1.4, label='DEFAULT P50 (4.13 ms)')
    ax.axvline(s42['policies']['BOTH_CS']['fg_span_p50_ms'], color=EMERALD, linestyle='--', lw=1.4, label='BOTH_CS P50 (2.66 ms)')
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8.5, fontfamily='Consolas')
    ax.invert_yaxis()
    ax.set_xlabel('FG_PLUS_BG_LOAD_CS Median Span (ms)', fontsize=9.8)
    ax.set_xlim(2.2, 4.72)
    ax.set_title('Forensic Catch: LOAD_CS vs Previous Trial\n(stage4_main_seed42 — Unflushed L2 Carryover)', fontsize=11, fontweight='bold', pad=24)
    ax.legend(loc='lower center', bbox_to_anchor=(0.5, 1.00), ncol=2, frameon=False, fontsize=8.2)
    ax.grid(axis='x', alpha=0.6)
    for b, v, n in zip(bars, vals, ns):
        ax.text(v + 0.03, b.get_y() + b.get_height() / 2, f'{v:.2f} ms (n={n})', va='center', fontsize=7.6, color=TEXT)
    plt.tight_layout()
    save(fig, '13_carryover_load_cs.png')


def main():
    dash = json.loads((DATA_DIR / 'dashboard_data.json').read_text(encoding='utf-8'))
    runs = dash['runs']
    chart_main_results(runs)
    chart_write_pressure(runs)
    chart_embedding(runs)
    chart_boundaries(runs)
    chart_delta_int(runs)
    chart_carryover(runs)
    print('[DONE] All 6 high-DPI charts generated cleanly.')


if __name__ == '__main__':
    main()
