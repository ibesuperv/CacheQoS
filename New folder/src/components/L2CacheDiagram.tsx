import { ArrowRight } from 'lucide-react';
import type { BenchmarkRun, PolicyKey } from '../types/cacheqos';
import { POLICY_KEYS, SERIES_META, formatMs, formatSignedPct } from '../utils/cacheqos';

interface L2CacheDiagramProps {
  run: BenchmarkRun;
  activePolicy: PolicyKey;
  onSelectPolicy: (pol: PolicyKey) => void;
}

const CACHE_SLOTS = 16;

const POLICY_MODEL: Record<
  PolicyKey,
  {
    fgSlots: number;
    bgReadSlots: number;
    bgDirtySlots: number;
    mechanism: string;
    loadTag: string;
    storeTag: string;
  }
> = {
  DEFAULT: {
    fgSlots: 4,
    bgReadSlots: 6,
    bgDirtySlots: 6,
    mechanism: 'Both BG reads and dirty writes allocate with normal priority, evicting the 2 MiB FG working set.',
    loadTag: 'LDG.E.STRONG.CTA',
    storeTag: 'STG.E.STRONG.CTA',
  },
  LOAD_CS: {
    fgSlots: 7,
    bgReadSlots: 2,
    bgDirtySlots: 7,
    mechanism: 'Read lines are demoted to evict-first, yet dirty write-back lines still occupy half the L2 budget.',
    loadTag: 'LDG.E.EF.SYS',
    storeTag: 'STG.E.STRONG.CTA',
  },
  STORE_CS: {
    fgSlots: 4,
    bgReadSlots: 10,
    bgDirtySlots: 2,
    mechanism: 'Demoting stores alone leaves default streaming reads free to flood and thrash the 4 MiB L2.',
    loadTag: 'LDG.E.STRONG.CTA',
    storeTag: 'STG.E.EF.SYS',
  },
  BOTH_CS: {
    fgSlots: 11,
    bgReadSlots: 2,
    bgDirtySlots: 3,
    mechanism: 'Both reads and writes carry evict-first hints, keeping FG lines resident with zero BG slowdown.',
    loadTag: 'LDG.E.EF.SYS',
    storeTag: 'STG.E.EF.SYS',
  },
};

export function L2CacheDiagram({ run, activePolicy, onSelectPolicy }: L2CacheDiagramProps) {
  const model = POLICY_MODEL[activePolicy];
  const polData = run.policies[activePolicy];
  const soloMs = run.fg_solo.fg_span_p50_ms;

  const slotKinds: Array<'fg' | 'bg-read' | 'bg-dirty'> = [];
  for (let i = 0; i < model.fgSlots; i++) slotKinds.push('fg');
  for (let i = 0; i < model.bgReadSlots; i++) slotKinds.push('bg-read');
  for (let i = 0; i < model.bgDirtySlots; i++) slotKinds.push('bg-dirty');

  const isSmallScale = (polData.fg_span_p50_ms ?? 1) < 0.5;
  const fgVal = isSmallScale
    ? `${((polData.fg_span_p50_ms ?? 0) * 1000).toFixed(1)} µs`
    : `${formatMs(polData.fg_span_p50_ms, 3)} ms`;
  const soloVal = isSmallScale
    ? `${((soloMs ?? 0) * 1000).toFixed(1)} µs`
    : `${formatMs(soloMs, 3)} ms`;

  const redPct = polData.paired_reduction_p50_pct ?? 0;

  return (
    <div className="bg-surface border border-hairline rounded-xl p-5 flex flex-col justify-between h-full">
      <div>
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div>
            <h2 className="text-sm font-semibold text-ink">Tesla T4 L2 Residency Model</h2>
            <p className="text-xs text-ink-muted mt-0.5">
              Conceptual 4 MiB shared L2 slot pressure · click a policy to inspect
            </p>
          </div>
          <span className="font-mono text-xs text-ink-muted tabular-nums">
            {run.run_id}
          </span>
        </div>

        <div
          role="tablist"
          aria-label="Cache hint policy selector"
          className="grid grid-cols-4 gap-1 p-1 bg-surface-subtle rounded-lg mb-4"
        >
          {POLICY_KEYS.map((pol) => {
            const active = activePolicy === pol;
            return (
              <button
                key={pol}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => onSelectPolicy(pol)}
                className={`px-2 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                  active
                    ? 'bg-surface text-ink shadow-xs border border-hairline'
                    : 'text-ink-secondary hover:text-ink border border-transparent'
                }`}
              >
                {SERIES_META[pol].shortLabel}
              </button>
            );
          })}
        </div>

        {/* Interactive Schematic SVG */}
        <svg
          viewBox="0 0 460 154"
          className="w-full h-auto block"
          role="img"
          aria-label={`Conceptual L2 cache residency diagram for ${activePolicy} showing ${model.fgSlots} foreground slots, ${model.bgReadSlots} background read slots, and ${model.bgDirtySlots} background write slots`}
        >
          {/* Left: SM Groups */}
          <rect x="4" y="10" width="112" height="58" rx="6" fill="#eff6ff" stroke="#93c5fd" strokeWidth="1" />
          <text x="14" y="29" className="fill-ink font-sans text-[11px] font-semibold">FG Stream</text>
          <text x="14" y="45" className="fill-ink-secondary font-mono text-[9.5px]">16 blk · cg</text>
          <text x="14" y="58" className="fill-pol-both font-mono text-[9px]">LDG.STRONG.GPU</text>

          <rect x="4" y="84" width="112" height="60" rx="6" fill="#f8fafc" stroke="#cbd5e1" strokeWidth="1" />
          <text x="14" y="103" className="fill-ink font-sans text-[11px] font-semibold">BG Stream</text>
          <text x="14" y="118" className="fill-ink-secondary font-mono text-[9px]">{model.loadTag}</text>
          <text x="14" y="132" className="fill-ink-secondary font-mono text-[9px]">{model.storeTag}</text>

          {/* Arrows into L2 */}
          <line x1="118" y1="39" x2="152" y2="56" stroke="#1d4ed8" strokeWidth="1.5" />
          <polygon points="154,57 146,57 149,51" fill="#1d4ed8" />

          <line
            x1="118"
            y1="114"
            x2="152"
            y2="98"
            stroke={activePolicy === 'BOTH_CS' ? '#0f766e' : '#d95f02'}
            strokeWidth="1.5"
            strokeDasharray={activePolicy === 'BOTH_CS' ? '4 3' : undefined}
          />
          <polygon
            points="154,97 149,103 146,97"
            fill={activePolicy === 'BOTH_CS' ? '#0f766e' : '#d95f02'}
          />

          {/* Center: 4 MiB Shared L2 Array */}
          <rect x="156" y="10" width="212" height="134" rx="8" fill="#f1f5f9" stroke="#cbd5e1" strokeWidth="1" />
          <text x="168" y="29" className="fill-ink font-sans text-[11px] font-semibold">Shared L2 Cache · 4 MiB</text>
          <text x="356" y="29" textAnchor="end" className="fill-ink-muted font-mono text-[9px]">40 SMs</text>

          {slotKinds.slice(0, CACHE_SLOTS).map((kind, idx) => {
            const col = idx % 4;
            const row = Math.floor(idx / 4);
            const x = 168 + col * 48;
            const y = 40 + row * 23;
            const fill =
              kind === 'fg'
                ? '#1d4ed8'
                : kind === 'bg-read'
                ? '#0f766e'
                : '#d95f02';
            const fillOpacity = kind === 'fg' ? 0.92 : activePolicy === 'BOTH_CS' ? 0.35 : 0.78;
            const shortLabel = kind === 'fg' ? 'FG' : kind === 'bg-read' ? 'RD' : 'WR';
            const textFill = kind === 'fg' || activePolicy !== 'BOTH_CS' ? '#ffffff' : '#0f172a';
            return (
              <g key={idx} className="transition-all duration-200">
                <rect
                  x={x}
                  y={y}
                  width="42"
                  height="18"
                  rx="3"
                  fill={fill}
                  fillOpacity={fillOpacity}
                />
                <text
                  x={x + 21}
                  y={y + 12}
                  textAnchor="middle"
                  fill={textFill}
                  className="font-mono text-[9px] font-medium"
                >
                  {shortLabel}
                </text>
              </g>
            );
          })}

          {/* Right: DRAM / HBM2 Eviction Path */}
          <line
            x1="370"
            y1="77"
            x2="394"
            y2="77"
            stroke="#64748b"
            strokeWidth="1.5"
            className="animate-cache-flow"
          />
          <rect x="398" y="34" width="58" height="86" rx="6" fill="#f8fafc" stroke="#cbd5e1" strokeWidth="1" />
          <text x="427" y="66" textAnchor="middle" className="fill-ink font-sans text-[10px] font-semibold">GDDR6</text>
          <text x="427" y="81" textAnchor="middle" className="fill-ink-muted font-mono text-[8.5px]">Evict /</text>
          <text x="427" y="93" textAnchor="middle" className="fill-ink-muted font-mono text-[8.5px]">Flush</text>
        </svg>

        {/* Legend */}
        <div className="flex flex-wrap items-center gap-4 text-[11px] text-ink-secondary mt-2 mb-3">
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-[2px] bg-pol-both" aria-hidden="true" />
            FG hot ({model.fgSlots}/{CACHE_SLOTS})
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-[2px] bg-pol-load" aria-hidden="true" />
            BG read ({model.bgReadSlots}/{CACHE_SLOTS})
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-[2px] bg-pol-default" aria-hidden="true" />
            BG dirty write ({model.bgDirtySlots}/{CACHE_SLOTS})
          </span>
        </div>

        <p className="text-xs text-ink-secondary leading-relaxed border-t border-hairline pt-3">
          {model.mechanism}
        </p>
      </div>

      {/* Live Measured Readout */}
      <div className="mt-4 pt-3 border-t border-hairline grid grid-cols-3 gap-3">
        <div>
          <div className="text-[11px] text-ink-muted">FG P50 Span</div>
          <div className="font-mono text-sm font-semibold text-ink tabular-nums mt-0.5">{fgVal}</div>
          <div className="font-mono text-[11px] text-ink-muted tabular-nums">Solo {soloVal}</div>
        </div>
        <div>
          <div className="text-[11px] text-ink-muted">vs DEFAULT</div>
          <div
            className={`font-mono text-sm font-semibold tabular-nums mt-0.5 ${
              redPct > 1 ? 'text-pol-load' : 'text-ink-secondary'
            }`}
          >
            {activePolicy === 'DEFAULT'
              ? 'Baseline'
              : redPct > 0
              ? `-${redPct.toFixed(1)}%`
              : formatSignedPct(-redPct, 1)}
          </div>
          <div className="font-mono text-[11px] text-ink-muted tabular-nums">
            {activePolicy === 'DEFAULT' ? 'ref. trial' : `${polData.paired_win_pct?.toFixed(0) ?? '0'}% win`}
          </div>
        </div>
        <div>
          <div className="text-[11px] text-ink-muted">BG Logical</div>
          <div className="font-mono text-sm font-semibold text-ink tabular-nums mt-0.5 flex items-center gap-1">
            {polData.bg_eff_gbps?.toFixed(1) ?? 'N/A'}
            <span className="text-[11px] font-normal text-ink-muted">GB/s</span>
          </div>
          <div className="text-[11px] text-ink-muted inline-flex items-center gap-0.5">
            {activePolicy === 'BOTH_CS' ? 'Optimal' : <><ArrowRight className="w-3 h-3" /> try Both</>}
          </div>
        </div>
      </div>
    </div>
  );
}
