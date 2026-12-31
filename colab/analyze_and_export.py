#!/usr/bin/env python3
# Standalone analysis and frontend JSON exporter for CacheQoS CSV outputs.
# Uses only the Python standard library so it works locally and on Colab with zero extra deps.

import argparse
import csv
import datetime
import json
import math
import sys
from pathlib import Path

POLICIES = ['DEFAULT', 'LOAD_CS', 'STORE_CS', 'BOTH_CS']


def percentile(values, p):
    if not values:
        return None
    s = sorted(values)
    idx = (p / 100.0) * (len(s) - 1)
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    frac = idx - lo
    return s[lo] * (1.0 - frac) + s[hi] * frac


def to_float(raw):
    if raw is None:
        return None
    txt = str(raw).strip()
    if txt == '' or txt.upper() in ('NA', 'N/A', 'NAN', 'NULL', 'NONE'):
        return None
    return float(txt)


def to_int(raw):
    if raw is None:
        return None
    txt = str(raw).strip()
    if txt == '' or txt.upper() in ('NA', 'N/A', 'NAN', 'NULL', 'NONE'):
        return None
    return int(float(txt))


def infer_family(run_id, meta):
    low = run_id.lower()
    if meta.get('requested_fg_delay_us') is not None or 'headstart' in low or low.startswith('hs_'):
        return 'embedding_headstart'
    if meta.get('fg_workload') == 'embedding_bag_sum_fp32' or low.startswith('emb_'):
        return 'embedding_bag'
    if 'reuse' in low:
        return 'synthetic_reuse'
    if 'fgsweep' in low or 'sweep' in low:
        return 'synthetic_fgsweep'
    if low.startswith('wp') or 'write_pressure' in low:
        return 'write_pressure'
    if 'main' in low or 'synth' in low:
        return 'synthetic_main'
    return 'other'


def bg_logical_bytes_per_trial(meta):
    if not meta:
        return None
    if 'bg_logical_read_bytes_per_trial' in meta and 'bg_logical_bulk_write_bytes_per_trial' in meta:
        return float(meta['bg_logical_read_bytes_per_trial']) + float(meta['bg_logical_bulk_write_bytes_per_trial'])
    if 'bg_mb' in meta and 'bg_passes' in meta:
        wp = float(meta.get('write_percent', 100)) / 100.0
        return (1.0 + wp) * float(meta['bg_mb']) * (1024.0 ** 2) * float(meta['bg_passes'])
    return None


def round_opt(val, digits=4):
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return None
    return round(float(val), digits)


def analyze_csv(csv_path):
    cand = csv_path.parent / (csv_path.stem + '.meta.json')
    meta_path = cand if cand.exists() else None
    meta = json.loads(meta_path.read_text(encoding='utf-8')) if meta_path else {}

    with csv_path.open('r', encoding='utf-8', newline='') as fh:
        reader = csv.DictReader(fh)
        fieldnames = reader.fieldnames or []
        required = {'round', 'config', 'fg_gpu_span_ms', 'valid_intervals'}
        if not required.issubset(set(fieldnames)):
            return None
        raw_rows = list(reader)

    bg_col = None
    if 'bg_eff_rw_gbps' in fieldnames:
        bg_col = 'bg_eff_rw_gbps'
    elif 'bg_eff_logical_rw_gbps' in fieldnames:
        bg_col = 'bg_eff_logical_rw_gbps'
    elif 'bg_eff_gbps' in fieldnames:
        bg_col = 'bg_eff_gbps'

    rows = []
    valid_rows = []
    for raw in raw_rows:
        bg_eff = to_float(raw.get(bg_col)) if bg_col else None
        norm = {
            'round': to_int(raw.get('round')),
            'exec_order': to_int(raw.get('exec_order')),
            'config': (raw.get('config') or '').strip(),
            'bg_policy': (raw.get('bg_policy') or '').strip(),
            'fg_event_ms': to_float(raw.get('fg_event_ms')),
            'fg_gpu_span_ms': to_float(raw.get('fg_gpu_span_ms')),
            'fg_union_ms': to_float(raw.get('fg_union_ms')),
            'bg_event_ms': to_float(raw.get('bg_event_ms')),
            'bg_gpu_span_ms': to_float(raw.get('bg_gpu_span_ms')),
            'bg_eff_gbps': bg_eff,
            'block_overlap_ms': to_float(raw.get('block_overlap_ms')),
            'block_overlap_pct_of_fg': to_float(raw.get('block_overlap_pct_of_fg')),
            'partial_overlap': to_int(raw.get('partial_overlap')),
            'fg_unique_sms': to_int(raw.get('fg_unique_sms')),
            'bg_unique_sms': to_int(raw.get('bg_unique_sms')),
            'shared_sms': to_int(raw.get('shared_sms')),
            'actual_bg_headstart_us': to_float(raw.get('actual_bg_headstart_us')),
            'write_percent': to_int(raw.get('write_percent')),
            'requested_fg_delay_us': to_int(raw.get('requested_fg_delay_us')),
            'valid_intervals': to_int(raw.get('valid_intervals')),
        }
        rows.append(norm)
        if norm['valid_intervals'] == 1:
            valid_rows.append(norm)

    if not meta and rows:
        if rows[0]['write_percent'] is not None:
            meta['write_percent'] = rows[0]['write_percent']
        if rows[0]['requested_fg_delay_us'] is not None:
            meta['requested_fg_delay_us'] = rows[0]['requested_fg_delay_us']

    bg_bytes = bg_logical_bytes_per_trial(meta)
    by_round = {}
    for r in valid_rows:
        if r['round'] is not None:
            by_round.setdefault(r['round'], {})[r['config']] = r

    solo_rows = [r for r in valid_rows if r['config'] == 'FG_SOLO']
    solo_spans = [r['fg_gpu_span_ms'] for r in solo_rows if r['fg_gpu_span_ms'] is not None]
    solo_evs = [r['fg_event_ms'] for r in solo_rows if r['fg_event_ms'] is not None]

    def_rows = [r for r in valid_rows if r['config'] == 'FG_PLUS_BG_DEFAULT']
    def_spans = [r['fg_gpu_span_ms'] for r in def_rows if r['fg_gpu_span_ms'] is not None]
    def_p50 = percentile(def_spans, 50)

    policies_out = {}
    for pol in POLICIES:
        conc = [r for r in valid_rows if r['config'] == f'FG_PLUS_BG_{pol}']
        bsolo = [r for r in valid_rows if r['config'] == f'BG_SOLO_{pol}']
        c_spans = [r['fg_gpu_span_ms'] for r in conc if r['fg_gpu_span_ms'] is not None]
        c_evs = [r['fg_event_ms'] for r in conc if r['fg_event_ms'] is not None]
        c_bg_ev_ms = [r['bg_event_ms'] for r in conc if r['bg_event_ms'] is not None]
        b_bg_ev_ms = [r['bg_event_ms'] for r in bsolo if r['bg_event_ms'] is not None]
        c_bg_gbps = [r['bg_eff_gbps'] for r in conc if r['bg_eff_gbps'] is not None]
        b_bg_gbps = [r['bg_eff_gbps'] for r in bsolo if r['bg_eff_gbps'] is not None]

        if bg_bytes is not None and c_bg_ev_ms and sum(c_bg_ev_ms) > 0:
            bg_eff_conc = (bg_bytes * len(c_bg_ev_ms)) / (sum(c_bg_ev_ms) * 1e-3) / 1e9
        else:
            bg_eff_conc = percentile(c_bg_gbps, 50)

        if bg_bytes is not None and b_bg_ev_ms and sum(b_bg_ev_ms) > 0:
            bg_eff_solo = (bg_bytes * len(b_bg_ev_ms)) / (sum(b_bg_ev_ms) * 1e-3) / 1e9
        else:
            bg_eff_solo = percentile(b_bg_gbps, 50)

        paired_red = []
        paired_save_us = []
        paired_wins = 0
        for rk, rmap in by_round.items():
            d_row = rmap.get('FG_PLUS_BG_DEFAULT')
            p_row = rmap.get(f'FG_PLUS_BG_{pol}')
            if d_row and p_row and d_row['fg_gpu_span_ms'] and p_row['fg_gpu_span_ms'] is not None:
                ds = d_row['fg_gpu_span_ms']
                ps = p_row['fg_gpu_span_ms']
                paired_red.append(((ds - ps) / ds) * 100.0)
                paired_save_us.append((ds - ps) * 1000.0)
                if ps < ds:
                    paired_wins += 1

        c_p50 = percentile(c_spans, 50)
        unpaired_red = ((def_p50 - c_p50) / def_p50 * 100.0) if (def_p50 and c_p50 is not None) else None
        ovs = [r['block_overlap_pct_of_fg'] for r in conc if r['block_overlap_pct_of_fg'] is not None]
        part_cnt = sum(
            1 for r in conc
            if (r['partial_overlap'] == 1) or (r['partial_overlap'] is None and r['block_overlap_pct_of_fg'] is not None and r['block_overlap_pct_of_fg'] < 95.0)
        )
        shared_cnt = sum(1 for r in conc if (r['shared_sms'] or 0) > 0)
        hs_vals = [r['actual_bg_headstart_us'] for r in conc if r['actual_bg_headstart_us'] is not None]

        policies_out[pol] = {
            'n': len(conc),
            'fg_span_p50_ms': round_opt(c_p50, 5),
            'fg_span_p95_ms': round_opt(percentile(c_spans, 95), 5),
            'fg_span_p99_ms': round_opt(percentile(c_spans, 99), 5),
            'fg_event_p50_ms': round_opt(percentile(c_evs, 50), 5),
            'fg_event_p95_ms': round_opt(percentile(c_evs, 95), 5),
            'paired_n': len(paired_red),
            'paired_reduction_p50_pct': round_opt(percentile(paired_red, 50), 3),
            'paired_saving_p50_us': round_opt(percentile(paired_save_us, 50), 3),
            'paired_win_pct': round_opt((100.0 * paired_wins / len(paired_red)) if paired_red else None, 2),
            'unpaired_p50_reduction_pct': round_opt(unpaired_red, 3),
            'bg_eff_gbps': round_opt(bg_eff_conc, 3),
            'bg_eff_gbps_solo': round_opt(bg_eff_solo, 3),
            'bg_eff_gbps_trial_p50': round_opt(percentile(c_bg_gbps, 50), 3),
            'overlap_min_pct': round_opt(min(ovs), 2) if ovs else None,
            'overlap_p50_pct': round_opt(percentile(ovs, 50), 2) if ovs else None,
            'partial_overlap_trial_pct': round_opt((100.0 * part_cnt / len(conc)) if conc else None, 2),
            'shared_sm_trial_pct': round_opt((100.0 * shared_cnt / len(conc)) if conc else None, 2),
            'headstart_us_min': round_opt(min(hs_vals), 2) if hs_vals else None,
            'headstart_us_p50': round_opt(percentile(hs_vals, 50), 2) if hs_vals else None,
            'headstart_us_max': round_opt(max(hs_vals), 2) if hs_vals else None,
        }

    # 2x2 factorial interaction contrast per round: BOTH_CS - LOAD_CS - STORE_CS + DEFAULT
    # Negative delta_int = super-additive latency reduction; positive = sub-additive.
    dint_ms = []
    dint_pct = []
    for rk, rmap in by_round.items():
        d_r = rmap.get('FG_PLUS_BG_DEFAULT')
        l_r = rmap.get('FG_PLUS_BG_LOAD_CS')
        s_r = rmap.get('FG_PLUS_BG_STORE_CS')
        b_r = rmap.get('FG_PLUS_BG_BOTH_CS')
        if all(x is not None and x['fg_gpu_span_ms'] is not None for x in (d_r, l_r, s_r, b_r)):
            di = b_r['fg_gpu_span_ms'] - l_r['fg_gpu_span_ms'] - s_r['fg_gpu_span_ms'] + d_r['fg_gpu_span_ms']
            dint_ms.append(di)
            if d_r['fg_gpu_span_ms'] > 0:
                dint_pct.append((di / d_r['fg_gpu_span_ms']) * 100.0)

    dint_p50_ms = percentile(dint_ms, 50)
    dint_p50_us = (dint_p50_ms * 1000.0) if dint_p50_ms is not None else None
    dint_p95_us = (percentile(dint_ms, 95) * 1000.0) if dint_ms else None
    dint_p5_us = (percentile(dint_ms, 5) * 1000.0) if dint_ms else None
    dint_pct_p50 = percentile(dint_pct, 50)

    regime = 'insufficient_data'
    if dint_p50_us is not None:
        if abs(dint_pct_p50) < 0.75:
            regime = 'near_additive'
        elif dint_p50_us < 0:
            regime = 'super_additive'
        else:
            regime = 'sub_additive'

    # Lightweight carryover diagnostic: conditioned on immediately preceding config.
    carryover = {}
    for target_pol in ('LOAD_CS', 'BOTH_CS'):
        target_cfg = f'FG_PLUS_BG_{target_pol}'
        grouped = {}
        for idx in range(1, len(rows)):
            cur = rows[idx]
            prev = rows[idx - 1]
            if cur['valid_intervals'] == 1 and cur['config'] == target_cfg and cur['fg_gpu_span_ms'] is not None:
                grouped.setdefault(prev['config'], []).append(cur['fg_gpu_span_ms'])
        if grouped:
            carryover[target_pol] = {
                k: {
                    'n': len(vals),
                    'fg_span_p50_ms': round_opt(percentile(vals, 50), 5),
                }
                for k, vals in sorted(grouped.items())
            }

    run_id = csv_path.stem
    return {
        'run_id': run_id,
        'csv_file': csv_path.name,
        'meta_file': meta_path.name if meta_path else None,
        'family': infer_family(run_id, meta),
        'bg_gbps_source_column': bg_col,
        'total_rows': len(rows),
        'valid_rows': len(valid_rows),
        'rejected_rows': len(rows) - len(valid_rows),
        'metadata': meta,
        'fg_solo': {
            'n': len(solo_rows),
            'fg_span_p50_ms': round_opt(percentile(solo_spans, 50), 5),
            'fg_span_p95_ms': round_opt(percentile(solo_spans, 95), 5),
            'fg_span_p99_ms': round_opt(percentile(solo_spans, 99), 5),
            'fg_event_p50_ms': round_opt(percentile(solo_evs, 50), 5),
            'fg_event_p95_ms': round_opt(percentile(solo_evs, 95), 5),
        },
        'policies': policies_out,
        'interaction': {
            'formula': 'BOTH_CS - LOAD_CS - STORE_CS + DEFAULT',
            'paired_n': len(dint_ms),
            'delta_int_p50_ms': round_opt(dint_p50_ms, 5),
            'delta_int_p50_us': round_opt(dint_p50_us, 2),
            'delta_int_p05_us': round_opt(dint_p5_us, 2),
            'delta_int_p95_us': round_opt(dint_p95_us, 2),
            'delta_int_pct_of_default': round_opt(dint_pct_p50, 3),
            'regime': regime,
        },
        'carryover_by_prev_config': carryover,
    }


def fmt(val, spec='.3f', suffix=''):
    if val is None:
        return 'N/A'
    return format(val, spec) + suffix


def print_summary_table(runs):
    if not runs:
        print('No compatible CacheQoS CSV files found.')
        return

    print('=' * 96)
    print('CacheQoS Run Summary (normalized bg_eff_gbps; paired % reduction vs DEFAULT)')
    print('=' * 96)
    for r in runs:
        m = r['metadata']
        meta_bits = [
            f"family={r['family']}",
            f"rows={r['valid_rows']}/{r['total_rows']}",
            f"rej={r['rejected_rows']}",
        ]
        if 'write_percent' in m:
            meta_bits.append(f"wp={m['write_percent']}%")
        if 'fg_kb' in m:
            meta_bits.append(f"fg={m['fg_kb']}KiB")
        if 'bg_mb' in m and 'bg_passes' in m:
            meta_bits.append(f"bg={m['bg_mb']}MiBx{m['bg_passes']}")
        if 'requested_fg_delay_us' in m:
            meta_bits.append(f"delay={m['requested_fg_delay_us']}us")
        if 'seed' in m:
            meta_bits.append(f"seed={m['seed']}")

        print(f"\n[{r['run_id']}]  " + ' | '.join(meta_bits))
        print(f"  FG_SOLO  n={r['fg_solo']['n']:<4}  P50={fmt(r['fg_solo']['fg_span_p50_ms'])} ms  "
              f"P95={fmt(r['fg_solo']['fg_span_p95_ms'])} ms  (bg_col={r['bg_gbps_source_column']})")
        header = (f"  {'Policy':<9} {'n':>5} {'P50(ms)':>9} {'P95(ms)':>9} {'PairRed%':>10} "
                  f"{'BG_GB/s':>9} {'SoloBG':>9} {'OvP50%':>8} {'HS(us)':>8}")
        print(header)
        print('  ' + '-' * (len(header) - 2))
        for pol in POLICIES:
            p = r['policies'][pol]
            print(
                f"  {pol:<9} {p['n']:>5} "
                f"{fmt(p['fg_span_p50_ms'], '.3f'):>9} "
                f"{fmt(p['fg_span_p95_ms'], '.3f'):>9} "
                f"{fmt(p['paired_reduction_p50_pct'], '+.2f', '%'):>10} "
                f"{fmt(p['bg_eff_gbps'], '.2f'):>9} "
                f"{fmt(p['bg_eff_gbps_solo'], '.2f'):>9} "
                f"{fmt(p['overlap_p50_pct'], '.1f', '%'):>8} "
                f"{fmt(p['headstart_us_p50'], '.1f'):>8}"
            )
        ix = r['interaction']
        print(
            f"  2x2 delta_int (n={ix['paired_n']}): "
            f"{fmt(ix['delta_int_p50_us'], '+.2f')} us "
            f"({fmt(ix['delta_int_pct_of_default'], '+.2f', '%')} of DEFAULT)  "
            f"[{ix['regime']}]"
        )
    print('\n' + '=' * 96)


def main():
    parser = argparse.ArgumentParser(description='Analyze CacheQoS CSVs and export dashboard_data.json')
    parser.add_argument('run_dir', nargs='?', default='.', help='Directory containing CacheQoS CSV files')
    parser.add_argument('--out', default=None, help='Output JSON path (default: <run_dir>/dashboard_data.json)')
    args = parser.parse_args()

    run_dir = Path(args.run_dir).resolve()
    if not run_dir.exists() or not run_dir.is_dir():
        print(f'[ERROR] Directory not found: {run_dir}', file=sys.stderr)
        sys.exit(1)

    csv_files = sorted(run_dir.glob('*.csv'))
    runs = []
    skipped = []
    for cp in csv_files:
        res = analyze_csv(cp)
        if res is None:
            skipped.append(cp.name)
        else:
            runs.append(res)

    if skipped:
        print(f'[INFO] Skipped non-benchmark CSV(s): {", ".join(skipped)}')

    families = {}
    for r in runs:
        families.setdefault(r['family'], []).append(r['run_id'])

    payload = {
        'schema_version': '1.0',
        'generated_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'run_dir': str(run_dir),
        'summary': {
            'num_runs': len(runs),
            'total_rows': sum(r['total_rows'] for r in runs),
            'valid_rows': sum(r['valid_rows'] for r in runs),
            'rejected_rows': sum(r['rejected_rows'] for r in runs),
            'families': families,
        },
        'runs': runs,
    }

    out_path = Path(args.out).resolve() if args.out else (run_dir / 'dashboard_data.json')
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + '\n', encoding='utf-8')

    print_summary_table(runs)
    print(f'[OK] Exported {len(runs)} run(s) -> {out_path} ({out_path.stat().st_size} bytes)')


if __name__ == '__main__':
    main()
