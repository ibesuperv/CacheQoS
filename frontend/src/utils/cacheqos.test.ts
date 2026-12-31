import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {
  buildSummaryCsv,
  buildVivaBriefText,
  computeBgThroughputDeltaPct,
  computeCarryoverStats,
  computeInteractionDecomposition,
  getWritePressureSeries,
  parseDashboardData,
  pickPrimaryRun,
} from './cacheqos';

const rawJson = JSON.parse(fs.readFileSync('src/data/defaultDashboardData.json', 'utf-8'));

test('parseDashboardData accepts the bundled Tesla T4 dashboard_data.json', () => {
  const res = parseDashboardData(rawJson);
  assert.equal(res.ok, true);
  if (!res.ok) return;
  assert.equal(res.data.summary.num_runs, 6);
  assert.equal(res.data.summary.valid_rows, 1575);
  assert.equal(res.data.summary.rejected_rows, 0);
});

test('parseDashboardData rejects malformed JSON payloads', () => {
  assert.equal(parseDashboardData(null).ok, false);
  assert.equal(parseDashboardData({ runs: [] }).ok, false);
  assert.equal(parseDashboardData({ runs: [{ run_id: 'bad' }] }).ok, false);
});

test('pickPrimaryRun selects stage4_main_demo_s42 and computes super-additive metrics', () => {
  const res = parseDashboardData(rawJson);
  assert.equal(res.ok, true);
  if (!res.ok) return;
  const main = pickPrimaryRun(res.data.runs);
  assert.equal(main.run_id, 'stage4_main_demo_s42');
  assert.equal(main.interaction.regime, 'super_additive');
  assert.equal(main.interaction.delta_int_p50_us, -981.95);

  const bgDelta = computeBgThroughputDeltaPct(main, 'BOTH_CS');
  assert.ok(bgDelta !== null && bgDelta > 8.0 && bgDelta < 8.6);
});

test('getWritePressureSeries returns 0%, 25%, 100% sorted monotonically', () => {
  const res = parseDashboardData(rawJson);
  assert.equal(res.ok, true);
  if (!res.ok) return;
  const series = getWritePressureSeries(res.data.runs, 42);
  assert.deepEqual(
    series.map((r) => r.metadata.write_percent),
    [0, 25, 100]
  );

  const d0 = computeInteractionDecomposition(series[0]);
  const d25 = computeInteractionDecomposition(series[1]);
  const d100 = computeInteractionDecomposition(series[2]);

  // Paired interaction magnitude should intensify monotonically with write pressure
  assert.ok(d0.pairedDeltaIntUs > d25.pairedDeltaIntUs);
  assert.ok(d25.pairedDeltaIntUs > d100.pairedDeltaIntUs);
  assert.equal(series[0].interaction.regime, 'near_additive');
  assert.equal(series[2].interaction.regime, 'super_additive');
});

test('computeCarryoverStats exposes larger LOAD_CS spread than BOTH_CS on main run', () => {
  const res = parseDashboardData(rawJson);
  assert.equal(res.ok, true);
  if (!res.ok) return;
  const main = pickPrimaryRun(res.data.runs);
  const loadStats = computeCarryoverStats(main, 'LOAD_CS');
  const bothStats = computeCarryoverStats(main, 'BOTH_CS');

  assert.ok(loadStats.entries.length >= 6);
  assert.ok(bothStats.entries.length >= 6);
  assert.ok(loadStats.spreadMs > bothStats.spreadMs * 3);
});

test('CSV and Viva brief exporters produce non-empty structured output', () => {
  const res = parseDashboardData(rawJson);
  assert.equal(res.ok, true);
  if (!res.ok) return;
  const csv = buildSummaryCsv(res.data.runs);
  const lines = csv.trim().split('\n');
  assert.equal(lines.length, 1 + 6 * 4);
  const brief = buildVivaBriefText(res.data);
  assert.ok(brief.includes('stage4_main_demo_s42'));
  assert.ok(brief.includes('35.86%'));
});
