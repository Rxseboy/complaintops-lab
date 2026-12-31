import { useMemo, useState } from 'react';
import type { AggregateData, DemoCase } from '../types';
import { asNum, asObj, int, labelize, pct, productShort } from '../lib/format';
import { Badge, EmptyState, Metric, Panel, SectionHeader } from '../components/Ui';

type ErrorFilter = 'all' | 'false_positive' | 'false_negative' | 'extraction' | 'duplicate';

export function ErrorsView({
  cases,
  aggregate,
  onOpenCase,
  onOpenEvidence,
}: {
  cases: DemoCase[];
  aggregate: AggregateData;
  onOpenCase: (id: string) => void;
  onOpenEvidence: (id: string) => void;
}) {
  const [filter, setFilter] = useState<ErrorFilter>('all');
  const fps = useMemo(() => cases.filter((c) => c.error_type === 'false_positive'), [cases]);
  const fns = useMemo(() => cases.filter((c) => c.error_type === 'false_negative'), [cases]);
  const extractionFailures = useMemo(
    () => cases.filter((c) => c.llm_evidence !== null && !c.llm_evidence.schema_valid),
    [cases],
  );
  const duplicateEdges = useMemo(
    () => cases.filter((c) => c.exact_dup || c.near_dup_cluster_id !== null),
    [cases],
  );

  const shown = useMemo(() => {
    if (filter === 'false_positive') return fps;
    if (filter === 'false_negative') return fns;
    if (filter === 'extraction') return extractionFailures;
    if (filter === 'duplicate') return duplicateEdges;
    const seen = new Set<string>();
    return [...fps, ...fns, ...extractionFailures, ...duplicateEdges].filter((c) => {
      if (seen.has(c.case_id)) return false;
      seen.add(c.case_id);
      return true;
    });
  }, [filter, fps, fns, extractionFailures, duplicateEdges]);

  const gold = asObj(asObj(aggregate.metrics.gold).g6);
  const calibration = asObj(asObj(aggregate.metrics.calibration).primary);
  const gateG7 = asObj(calibration.gate_g7);
  const filters: { id: ErrorFilter; label: string; count: number }[] = [
    { id: 'all', label: 'All error & edge cases', count: new Set([...fps, ...fns, ...extractionFailures, ...duplicateEdges].map((c) => c.case_id)).size },
    { id: 'false_positive', label: 'False positives', count: fps.length },
    { id: 'false_negative', label: 'False negatives', count: fns.length },
    { id: 'extraction', label: 'Extraction failures', count: extractionFailures.length },
    { id: 'duplicate', label: 'Template / duplicate edges', count: duplicateEdges.length },
  ];

  return (
    <div>
      <SectionHeader
        eyebrow="05 · Error Gallery"
        title="Errors are the product lesson, not a footnote."
        lead="Curated redacted examples where the calibrated score disagrees with the historical company-reported outcome proxy, where extraction failed verification, or where duplicate/template signals need human care. Labels and probabilities are historical associations — never merit or legal judgments."
      />

      <div className="metric-grid">
        <Metric label="False positives in demo" value={fps.length} note="Score ≥ validation threshold; historical outcome = explanation only" tone="warn" />
        <Metric label="False negatives in demo" value={fns.length} note="Score < threshold; historical outcome = relief" tone="warn" />
        <Metric label="Extraction schema failures in demo" value={extractionFailures.length} note={`Gold-set schema-valid rate ${pct(gold.schema_valid_rate, 1)}`} tone={asNum(gold.schema_valid_rate) >= 0.99 ? 'good' : 'bad'} />
        <Metric label="Selective error @80% coverage" value={pct(asNum(calibration.test_calibrated ? asObj(calibration.test_calibrated).selective_error_80 : NaN), 1)} note={`${pct(gateG7.relative_selective_error_improvement_80, 1)} relative improvement vs full coverage`} tone="accent" />
        <Metric label="Duplicate/template demo rows" value={duplicateEdges.length} note="Exact-hash or near-dup cluster (advisory only)" />
      </div>

      <Panel
        title="Explore curated errors"
        subtitle={`${int(aggregate.demo_cases)} deterministic demo cases · curated error and edge examples are not prevalence-representative.`}
      >
        <div className="chip-row" role="group" aria-label="Filter error gallery">
          {filters.map((f) => (
            <button
              key={f.id}
              type="button"
              className={`chip ${filter === f.id ? 'chip-active' : ''}`}
              aria-pressed={filter === f.id}
              onClick={() => setFilter(f.id)}
            >
              {f.label} <span className="chip-count">{f.count}</span>
            </button>
          ))}
        </div>

        {shown.length === 0 ? (
          <EmptyState title="No cases in this error category">
            The deterministic demo draw may have no example for this category. Switch to another category or inspect the full test-cohort metrics.
          </EmptyState>
        ) : (
          <div className="error-grid">
            {shown.map((c) => {
              const ev = c.llm_evidence;
              const flags: string[] = [];
              if (c.error_type) flags.push(c.error_type === 'false_positive' ? 'False positive' : 'False negative');
              if (ev && !ev.schema_valid) flags.push('Extraction schema failure');
              if (c.exact_dup) flags.push('Exact duplicate');
              if (c.near_dup_cluster_id) flags.push(`Near-dup cluster ${c.near_dup_cluster_id} (size ${c.near_dup_cluster_size})`);
              return (
                <article className="error-card" key={c.case_id}>
                  <header className="error-card-head">
                    <div>
                      <span className="eyebrow">{c.case_id}</span>
                      <h3>{productShort(c.product)}</h3>
                      <p className="muted">{c.issue}</p>
                    </div>
                    <div className="error-badges">
                      <Badge tone={c.risk_band}>{pct(c.relief_probability)} predicted</Badge>
                      <Badge tone={c.historical_relief === 1 ? 'info' : 'muted'}>
                        Historical: {c.historical_relief === 1 ? 'relief' : 'explanation only'}
                      </Badge>
                    </div>
                  </header>

                  <div className="error-flags">
                    {flags.map((f) => (
                      <span className="flag" key={f}>
                        {f}
                      </span>
                    ))}
                  </div>

                  <p className="error-why">
                    {c.error_type === 'false_positive'
                      ? `The calibrated score (${pct(c.relief_probability)}) exceeded the validation threshold (${c.threshold.toFixed(2)}), but the historical company response was explanation only. Possible drivers: company-specific response mix, unmodeled complaint substance, or label-proxy noise.`
                      : c.error_type === 'false_negative'
                        ? `The calibrated score (${pct(c.relief_probability)}) fell below the validation threshold (${c.threshold.toFixed(2)}), yet the historical company response was relief. False negatives matter when recall is the operational priority.`
                        : ev && !ev.schema_valid
                          ? 'The local model failed fixed-schema validation after one bounded repair attempt. Extraction was withheld and counted in the failure taxonomy; no fields were used.'
                          : 'This row carries a duplicate/template or calibration edge signal. Templates can be legitimate; duplicate flags never auto-reject a complaint.'}
                  </p>

                  <blockquote className="narrative-box small-box">
                    {c.narrative_excerpt || 'No narrative available for this historical row.'}
                  </blockquote>

                  <div className="error-meta muted">
                    Confidence: {labelize(c.confidence)}
                    {c.abstain_reasons.length ? ` (${c.abstain_reasons.join('; ')})` : ''} · bin{' '}
                    {c.calibration_bin ? `${c.calibration_bin.index}: ${pct(c.calibration_bin.empirical_rate)} empirical${c.calibration_bin.n !== undefined ? ` (n=${c.calibration_bin.n.toLocaleString('en-US')})` : ''}` : 'n/a'} · included as{' '}
                    {labelize(c.inclusion_reason)}
                  </div>

                  <div className="case-actions">
                    <button type="button" className="btn" onClick={() => onOpenCase(c.case_id)}>
                      Open in Triage
                    </button>
                    {ev ? (
                      <button type="button" className="btn btn-primary" onClick={() => onOpenEvidence(c.case_id)}>
                        Open Evidence Card
                      </button>
                    ) : null}
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </Panel>

      <div className="callout">
        <strong>Error interpretation guardrails.</strong> The historical label is a company-reported response category, not whether a
        complaint was valid. False positives/negatives are measured against that proxy; they do not establish model fault, company
        wrongdoing, or complaint merit. Gold extraction failures are counted against the whole gold sample (n={int(gold.gold_set_size)}),
        not just the demo subset.
      </div>
    </div>
  );
}
