import type { DemoCase } from '../types';
import { dec, labelize, pct, productShort, riskLabel } from '../lib/format';
import { Badge, KeyValue } from './Ui';

export function CaseDetail({
  item,
  onOpenEvidence,
  onOpenDuplicates,
}: {
  item: DemoCase;
  onOpenEvidence?: (id: string) => void;
  onOpenDuplicates?: () => void;
}) {
  const bin = item.calibration_bin;
  const cluster = item.near_dup_cluster_id;
  const ev = item.llm_evidence;
  return (
    <div className="case-detail" data-testid="case-detail">
      <div className="case-detail-head">
        <div>
          <p className="eyebrow">Selected case · {item.case_id}</p>
          <h2>{productShort(item.product)}</h2>
          <p className="muted">
            {item.issue}
            {item.sub_issue ? ` · ${item.sub_issue}` : ''}
          </p>
        </div>
        <div className="case-head-badges">
          <Badge tone={item.risk_band}>{riskLabel(item.risk_band)} risk</Badge>
          {item.narrative_available ? <Badge tone="info">Narrative</Badge> : <Badge tone="muted">No narrative</Badge>}
          {item.exact_dup ? <Badge tone="medium">Exact duplicate</Badge> : null}
          {cluster ? <Badge tone="medium">Near-dup cluster</Badge> : null}
          {ev ? <Badge tone="info">Experimental LLM evidence</Badge> : null}
          {item.error_type ? (
            <Badge tone="high">{item.error_type === 'false_positive' ? 'Error: false positive' : 'Error: false negative'}</Badge>
          ) : null}
        </div>
      </div>

      <div className="case-detail-grid">
        <div>
          <KeyValue
            rows={[
              ['Calibrated relief probability (historical)', <strong key="p">{pct(item.relief_probability)}</strong>],
              ['Confidence / abstention', `${labelize(item.confidence)}${item.abstain_reasons.length ? ` — ${item.abstain_reasons.join('; ')}` : ''}`],
              [
                'Calibration bin',
                bin
                  ? `${labelize(item.confidence)} · bin ${bin.index}: empirical ${dec(bin.empirical_rate)}${bin.n !== undefined ? ` (n=${bin.n.toLocaleString('en-US')})` : ''}`
                  : 'No calibration bin available',
              ],
              ['Decision threshold (validation-selected)', dec(item.threshold)],
              ['Narrative-model probability', item.narrative_probability === null ? 'Not scored (no narrative)' : dec(item.narrative_probability)],
              ['Historical outcome proxy', item.historical_relief === 1 ? 'Company-reported relief' : 'Company-reported explanation only'],
              ['Narrative-model risk band', 'Bands use calibrated structured score; not a decision'],
              ['Company group', labelize(item.company_group)],
              ['State / channel / month', `${item.state ?? '—'} · ${item.channel} · ${item.month}`],
              ['Tags', item.tags.length ? item.tags.join(', ') : 'None'],
              ['Model version', item.model_version],
            ]}
          />
          <div className="case-actions">
            {ev ? (
              <button type="button" className="btn btn-primary" onClick={() => onOpenEvidence?.(item.case_id)}>
                Open evidence card
              </button>
            ) : null}
            {cluster && onOpenDuplicates ? (
              <button type="button" className="btn" onClick={onOpenDuplicates}>
                Inspect duplicate cluster
              </button>
            ) : null}
          </div>
        </div>
        <div>
          <div className="excerpt-label">Redacted narrative excerpt</div>
          <blockquote className="narrative-box">
            {item.narrative_excerpt || 'No narrative in this historical row.'}
          </blockquote>
          <p className="fine-print">
            Excerpt truncated to 700 characters and PII-scrubbed before export. Scores are precomputed historical associations;
            they are not a merit, legal, or company-performance judgment. Duplicate flags never auto-reject a complaint.
          </p>
        </div>
      </div>
    </div>
  );
}
