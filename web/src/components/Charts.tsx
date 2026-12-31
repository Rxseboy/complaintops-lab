import { asArr, asNum, asStr } from '../lib/format';

interface CurvePoint {
  x: number;
  y: number;
  n?: number;
}

function extractReliability(raw: unknown): CurvePoint[] {
  return asArr(raw)
    .map((item) => {
      const o = typeof item === 'object' && item !== null ? (item as Record<string, unknown>) : {};
      const x = asNum(o.mean_pred, asNum(o.mean_predicted, NaN));
      const y = asNum(o.frac_pos, asNum(o.empirical_rate, NaN));
      const n = asNum(o.n, NaN);
      return { x, y, n: Number.isFinite(n) ? n : undefined };
    })
    .filter((p) => Number.isFinite(p.x) && Number.isFinite(p.y));
}

function extractRiskCoverage(raw: unknown): CurvePoint[] {
  return asArr(raw)
    .map((item) => {
      const o = typeof item === 'object' && item !== null ? (item as Record<string, unknown>) : {};
      const x = asNum(o.coverage, NaN);
      const y = asNum(o.selective_error, asNum(o.error, NaN));
      const n = asNum(o.n, NaN);
      return { x, y, n: Number.isFinite(n) ? n : undefined };
    })
    .filter((p) => Number.isFinite(p.x) && Number.isFinite(p.y))
    .sort((a, b) => a.x - b.x);
}

export function ReliabilityChart({
  calibrated,
  uncalibrated,
}: {
  calibrated: unknown;
  uncalibrated?: unknown;
}) {
  const cal = extractReliability(calibrated);
  const uncal = extractReliability(uncalibrated);
  const W = 580;
  const H = 330;
  const pad = { left: 52, right: 20, top: 22, bottom: 46 };
  const iw = W - pad.left - pad.right;
  const ih = H - pad.top - pad.bottom;
  const sx = (v: number) => pad.left + v * iw;
  const sy = (v: number) => pad.top + (1 - v) * ih;
  const ticks = [0, 0.2, 0.4, 0.6, 0.8, 1];

  if (cal.length === 0) {
    return <p className="muted">Reliability series unavailable in this artifact.</p>;
  }

  return (
    <figure className="chart-figure" data-testid="reliability-chart">
      <figcaption>Reliability diagram — predicted probability vs empirical relief rate (test cohort, equal-width bins)</figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Reliability diagram comparing predicted probability with empirical relief rate">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={sx(t)} x2={sx(t)} y1={pad.top} y2={pad.top + ih} className="chart-grid" />
            <line x1={pad.left} x2={pad.left + iw} y1={sy(t)} y2={sy(t)} className="chart-grid" />
            <text x={sx(t)} y={H - 24} textAnchor="middle" className="chart-tick">
              {t.toFixed(1)}
            </text>
            <text x={pad.left - 10} y={sy(t) + 4} textAnchor="end" className="chart-tick">
              {t.toFixed(1)}
            </text>
          </g>
        ))}
        <line x1={sx(0)} y1={sy(0)} x2={sx(1)} y2={sy(1)} className="chart-diagonal" />
        {uncal.length > 0 ? (
          <polyline
            className="chart-line chart-line-muted"
            points={uncal.map((p) => `${sx(Math.min(1, Math.max(0, p.x)))},${sy(Math.min(1, Math.max(0, p.y)))}`).join(' ')}
          />
        ) : null}
        <polyline
          className="chart-line chart-line-accent"
          points={cal.map((p) => `${sx(Math.min(1, Math.max(0, p.x)))},${sy(Math.min(1, Math.max(0, p.y)))}`).join(' ')}
        />
        {cal.map((p, i) => (
          <circle key={`c-${i}`} cx={sx(Math.min(1, Math.max(0, p.x)))} cy={sy(Math.min(1, Math.max(0, p.y)))} r="4.5" className="chart-dot chart-dot-accent" />
        ))}
        {uncal.map((p, i) => (
          <circle key={`u-${i}`} cx={sx(Math.min(1, Math.max(0, p.x)))} cy={sy(Math.min(1, Math.max(0, p.y)))} r="3" className="chart-dot chart-dot-muted" />
        ))}
        <text x={pad.left + iw / 2} y={H - 6} textAnchor="middle" className="chart-axis-title">
          Mean predicted probability
        </text>
        <text x={14} y={pad.top + ih / 2} textAnchor="middle" transform={`rotate(-90 14 ${pad.top + ih / 2})`} className="chart-axis-title">
          Empirical positive rate
        </text>
      </svg>
      <div className="chart-legend">
        <span>
          <span className="legend-line legend-line-accent" /> Calibrated (isotonic, selected on validation)
        </span>
        {uncal.length > 0 ? (
          <span>
            <span className="legend-line legend-line-muted" /> Uncalibrated
          </span>
        ) : null}
        <span>
          <span className="legend-line legend-line-diagonal" /> Perfect calibration
        </span>
      </div>
      <details className="chart-data">
        <summary>View chart data ({cal.length} bins)</summary>
        <table className="data-table compact">
          <thead>
            <tr>
              <th>Mean predicted</th>
              <th>Empirical rate</th>
              <th>n</th>
            </tr>
          </thead>
          <tbody>
            {cal.map((p, i) => (
              <tr key={i}>
                <td>{p.x.toFixed(3)}</td>
                <td>{p.y.toFixed(3)}</td>
                <td>{p.n !== undefined ? Math.round(p.n).toLocaleString('en-US') : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}

export function RiskCoverageChart({ raw }: { raw: unknown }) {
  const points = extractRiskCoverage(raw);
  const W = 580;
  const H = 330;
  const pad = { left: 56, right: 20, top: 22, bottom: 46 };
  const iw = W - pad.left - pad.right;
  const ih = H - pad.top - pad.bottom;
  const maxY = Math.max(0.05, ...points.map((p) => p.y)) * 1.15;
  const sx = (v: number) => pad.left + Math.min(1, Math.max(0, v)) * iw;
  const sy = (v: number) => pad.top + (1 - Math.min(1, v / maxY)) * ih;
  const xTicks = [0, 0.2, 0.4, 0.6, 0.8, 1];
  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((t) => t * maxY);

  if (points.length === 0) {
    return <p className="muted">Risk–coverage series unavailable in this artifact.</p>;
  }

  return (
    <figure className="chart-figure" data-testid="risk-coverage-chart">
      <figcaption>Risk–coverage curve — selective error among the most confident share of test rows</figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Risk coverage chart showing selective error decreases as coverage shrinks">
        {xTicks.map((t) => (
          <g key={`x-${t}`}>
            <line x1={sx(t)} x2={sx(t)} y1={pad.top} y2={pad.top + ih} className="chart-grid" />
            <text x={sx(t)} y={H - 24} textAnchor="middle" className="chart-tick">
              {`${Math.round(t * 100)}%`}
            </text>
          </g>
        ))}
        {yTicks.map((t, i) => (
          <g key={`y-${i}`}>
            <line x1={pad.left} x2={pad.left + iw} y1={sy(t)} y2={sy(t)} className="chart-grid" />
            <text x={pad.left - 10} y={sy(t) + 4} textAnchor="end" className="chart-tick">
              {t.toFixed(2)}
            </text>
          </g>
        ))}
        <polyline
          className="chart-line chart-line-accent"
          points={points.map((p) => `${sx(p.x)},${sy(p.y)}`).join(' ')}
        />
        {points.map((p, i) => (
          <circle key={i} cx={sx(p.x)} cy={sy(p.y)} r="4" className="chart-dot chart-dot-accent" />
        ))}
        <text x={pad.left + iw / 2} y={H - 6} textAnchor="middle" className="chart-axis-title">
          Coverage (share of test rows retained)
        </text>
        <text x={15} y={pad.top + ih / 2} textAnchor="middle" transform={`rotate(-90 15 ${pad.top + ih / 2})`} className="chart-axis-title">
          Selective error rate
        </text>
      </svg>
      <details className="chart-data">
        <summary>View chart data ({points.length} points)</summary>
        <table className="data-table compact">
          <thead>
            <tr>
              <th>Coverage</th>
              <th>Selective error</th>
              <th>n</th>
            </tr>
          </thead>
          <tbody>
            {points.map((p, i) => (
              <tr key={i}>
                <td>{`${(p.x * 100).toFixed(1)}%`}</td>
                <td>{p.y.toFixed(3)}</td>
                <td>{p.n !== undefined ? Math.round(p.n).toLocaleString('en-US') : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}

export function MiniBar({
  value,
  max = 1,
  label,
}: {
  value: unknown;
  max?: number;
  label?: string;
}) {
  const n = asNum(value, 0);
  const width = Math.max(0, Math.min(100, (n / max) * 100));
  return (
    <span className="mini-bar" title={label ?? asStr(value)}>
      <span className="mini-bar-fill" style={{ width: `${width}%` }} />
    </span>
  );
}
