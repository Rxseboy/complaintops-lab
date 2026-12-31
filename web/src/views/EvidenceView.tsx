import { useMemo } from 'react';
import type { AggregateData, DemoCase, LlmExtraction, SpanItem } from '../types';
import { asNum, asObj, dec, int, labelize, pct, productShort } from '../lib/format';
import { Badge, EmptyState, KeyValue, Metric, Panel, SectionHeader } from '../components/Ui';
import { EvidenceExcerpt } from '../components/EvidenceExcerpt';

const FIELD_GROUPS: { key: keyof LlmExtraction; label: string }[] = [
  { key: 'dates', label: 'Dates' },
  { key: 'amounts', label: 'Amounts' },
  { key: 'companies_mentioned', label: 'Companies mentioned' },
  { key: 'relief_requested', label: 'Relief requested' },
  { key: 'chronology', label: 'Chronology' },
];

function formatItemValue(field: string, item: SpanItem): string {
  if (field === 'amounts' && item.currency) return `${item.value} ${item.currency}`;
  return String(item.value);
}

export function EvidenceView({
  cases,
  aggregate,
  selectedId,
  onSelect,
  onGoTriage,
}: {
  cases: DemoCase[];
  aggregate: AggregateData;
  selectedId: string | null;
  onSelect: (id: string) => void;
  onGoTriage: () => void;
}) {
  const evidenceCases = useMemo(() => cases.filter((c) => c.llm_evidence), [cases]);
  const selected =
    evidenceCases.find((c) => c.case_id === selectedId) ??
    evidenceCases.find((c) => c.llm_evidence?.schema_valid) ??
    evidenceCases[0] ??
    null;
  const gold = asObj(aggregate.metrics.gold);
  const g6 = asObj(gold.g6);
  const regex = asObj(gold.regex_baseline);
  const perField = asObj(gold.per_field);
  const regexPerField = asObj(regex.per_field);
  const model = asObj(gold.model);

  if (!selected) {
    return (
      <div>
        <SectionHeader
          eyebrow="02 · Evidence Card"
          title="Grounded, span-verified extraction"
          lead="A local quantized Qwen2.5-1.5B-Instruct model proposes structured fields; exact-substring verification removes ungrounded items. LLM extraction is experimental and not used in the triage scores."
        />
        <EmptyState
          title="No LLM evidence cases are included in this demo export"
          action={
            <button type="button" className="btn" onClick={onGoTriage}>
              Back to Triage Workbench
            </button>
          }
        >
          The demo bundle has no case with precomputed extraction evidence. Run the local extraction script or inspect the
          Metrics view for the gold-set evaluation.
        </EmptyState>
      </div>
    );
  }

  const ev = selected.llm_evidence!;
  const grounding = asObj(ev.grounding);
  const unsupported = ev.unsupported_fields ?? [];
  const extraction = ev.extraction;
  const fieldsTotal = asNum(grounding.fields_total, 0);
  const grounded = asNum(grounding.grounded, 0);
  const groundingRate = fieldsTotal > 0 ? grounded / fieldsTotal : 1;

  return (
    <div>
      <SectionHeader
        eyebrow="02 · Evidence Card"
        title="Grounded, span-verified extraction"
        lead="A local quantized Qwen2.5-1.5B-Instruct model proposes structured fields; exact-substring verification removes ungrounded items. This component is experimental and never feeds the calibrated triage score."
      >
        <label className="field inline-field">
          <span>Evidence case</span>
          <select
            value={selected.case_id}
            onChange={(e) => onSelect(e.target.value)}
            aria-label="Select a case with LLM evidence"
          >
            {evidenceCases.map((c) => (
              <option key={c.case_id} value={c.case_id}>
                {c.case_id} · {productShort(c.product)} · {labelize(c.issue)}
              </option>
            ))}
          </select>
        </label>
      </SectionHeader>

      <div className="metric-grid">
        <Metric
          label="Schema-valid rate"
          value={pct(g6.schema_valid_rate, 1)}
          note={`Gold-set n=${int(g6.gold_set_size)} · threshold ≥99%`}
          tone={asNum(g6.schema_valid_rate) >= 0.99 ? 'good' : 'bad'}
        />
        <Metric
          label="Field micro-F1"
          value={dec(g6.field_micro_f1, 3)}
          note="Per-field exact value match vs rule-assisted reference; threshold ≥0.80"
          tone={asNum(g6.field_micro_f1) >= 0.8 ? 'good' : 'bad'}
        />
        <Metric
          label="Span grounding"
          value={pct(g6.span_grounding_rate, 1)}
          note={`Exact substring or value consistency · target ≥95% · unsupported ${pct(g6.unsupported_rate, 1)}`}
          tone={asNum(g6.span_grounding_rate) >= 0.95 ? 'good' : 'bad'}
        />
        <Metric
          label="LLM latency p50 / p95"
          value={`${dec(asNum(asObj(g6.latency_ms).p50) / 1000, 1)} / ${dec(asNum(asObj(g6.latency_ms).p95) / 1000, 1)} s`}
          note="Local CPU, 1,500-token cap, max 300 new tokens · recorded per gold case"
          tone="warn"
        />
        <Metric
          label="This case grounding"
          value={ev.schema_valid ? `${grounded}/${fieldsTotal} grounded` : 'Schema invalid'}
          note={`${pct(groundingRate, 1)} of emitted list items passed verification`}
          tone={ev.schema_valid && groundingRate >= 0.95 ? 'good' : 'bad'}
        />
      </div>

      <div className="evidence-layout">
        <div className="evidence-main">
          <Panel
            title={`${selected.case_id} · ${productShort(selected.product)}`}
            subtitle={`${selected.issue}${selected.sub_issue ? ` · ${selected.sub_issue}` : ''} · ${selected.month} · ${labelize(selected.company_group)}`}
            actions={
              <div className="case-head-badges">
                {ev.schema_valid ? <Badge tone="low">Schema valid</Badge> : <Badge tone="high">Schema invalid</Badge>}
                {ev.schema_valid && groundingRate >= 0.95 ? (
                  <Badge tone="low">Grounding ≥95%</Badge>
                ) : (
                  <Badge tone="high">Grounding below 95%</Badge>
                )}
                <Badge tone="info">Experimental</Badge>
              </div>
            }
          >
            <div className="llm-model-line">
              <span className="mono">{ev.model}</span> · local quantized CPU extraction · {ev.experimental ? 'not in decision features' : ''}
              {model.gguf_sha256 ? <span className="hash" title="SHA-256 of GGUF model"> sha256 {String(model.gguf_sha256).slice(0, 12)}…</span> : null}
            </div>

            {!ev.schema_valid || !extraction ? (
              <div className="callout callout-danger" role="alert" data-testid="schema-failure">
                <strong>Schema validation failed for this case.</strong> The model output could not be parsed into the fixed schema
                even after one bounded repair attempt. The evidence card is withheld and the failure is counted in the gold-set
                failure taxonomy; no fields are used.
                {unsupported.length > 0 ? (
                  <ul>
                    {unsupported.map((u, i) => (
                      <li key={i}>
                        {u.field ?? 'field'} · {u.reason ?? 'invalid'}
                      </li>
                    ))}
                  </ul>
                ) : null}
              </div>
            ) : (
              <>
                <div className="extraction-summary">
                  <div>
                    <span className="eyebrow">Issue category</span>
                    <p>
                      <Badge tone="info">{labelize(String(extraction.alleged_issue_category))}</Badge>
                    </p>
                  </div>
                  <div>
                    <span className="eyebrow">Model summary (not ground truth)</span>
                    <p>{extraction.alleged_issue_summary || '—'}</p>
                  </div>
                </div>

                <EvidenceExcerpt text={selected.narrative_excerpt} extraction={extraction} />

                <div className="field-grid">
                  {FIELD_GROUPS.map((group) => {
                    const items = (extraction[group.key] as SpanItem[] | undefined) ?? [];
                    return (
                      <div className="field-card" key={group.key}>
                        <h3>
                          {group.label} <span className="count-pill">{items.length}</span>
                        </h3>
                        {items.length === 0 ? (
                          <p className="muted small">No grounded items emitted.</p>
                        ) : (
                          <ul className="field-list">
                            {items.map((item, idx) => (
                              <li key={idx}>
                                <span className="field-value">{formatItemValue(group.key, item)}</span>
                                <span className="field-span">“{item.span_text}”</span>
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                    );
                  })}
                </div>

                {unsupported.length > 0 ? (
                  <div className="callout callout-warn" data-testid="unsupported-fields">
                    <strong>Rejected by verification ({unsupported.length})</strong>
                    <p>
                      Ungrounded spans and value-contradicting items were removed before display and counted against the
                      grounding metric. They never appear as grounded evidence.
                    </p>
                    <ul>
                      {unsupported.map((u, i) => (
                        <li key={i}>
                          <span className="badge badge-muted">{u.field ?? 'field'}</span>{' '}
                          <span className="mono">{u.reason ?? 'invalid'}</span>
                          {u.value !== undefined ? ` · ${String(u.value)}` : ''}
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : (
                  <p className="grounding-ok">All emitted list items for this case passed exact-span and value-consistency checks.</p>
                )}
              </>
            )}
          </Panel>
        </div>

        <div className="evidence-side">
          <Panel title="Case calibration context">
            <KeyValue
              rows={[
                ['Calibrated structured score', `${pct(selected.relief_probability)} (${labelize(selected.risk_band)} band)`],
                ['Calibration bin empirical rate', selected.calibration_bin?.empirical_rate !== null && selected.calibration_bin ? pct(selected.calibration_bin.empirical_rate) : '—'],
                ['Narrative-model score', selected.narrative_probability === null ? 'Not scored' : dec(selected.narrative_probability)],
                ['Historical outcome', selected.historical_relief === 1 ? 'Relief (label proxy)' : 'Explanation only (label proxy)'],
                ['Confidence / abstention', labelize(selected.confidence)],
                ['Extraction inclusion', labelize(selected.inclusion_reason)],
              ]}
            />
            <p className="fine-print">
              Structured triage probability comes from the validation-calibrated GBDT on intake fields and is independent of the
              experimental LLM evidence extraction. Grounding verifies text spans and basic value consistency; it does not verify
              semantic correctness or legal meaning.
            </p>
          </Panel>

          <Panel title="Gold-set comparison" subtitle="Rule-assisted single-annotator reference labels; not independently adjudicated.">
            {Object.keys(perField).length === 0 ? (
              <p className="muted">Gold metrics are not yet present in this bundle.</p>
            ) : (
              <div className="table-wrap">
                <table className="data-table compact" data-testid="gold-table">
                  <thead>
                    <tr>
                      <th scope="col">Field</th>
                      <th scope="col">LLM F1</th>
                      <th scope="col">Regex F1</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.keys(perField).map((field) => (
                      <tr key={field}>
                        <td>{labelize(field)}</td>
                        <td className="num">{dec(asObj(perField[field]).f1, 3)}</td>
                        <td className="num">{dec(asObj(regexPerField[field]).f1, 3)}</td>
                      </tr>
                    ))}
                    <tr className="total-row">
                      <td>Micro F1</td>
                      <td className="num">{dec(g6.field_micro_f1, 3)}</td>
                      <td className="num">{dec(regex.field_micro_f1, 3)}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            )}
            <p className="fine-print">
              The reference annotator shares rules with the regex baseline, so regex F1 is near ceiling by construction and is not
              an independent gold standard. This is a disclosed single-annotator limitation. {String(regex.note ?? '')}
            </p>
          </Panel>

          <Panel title="Verification pipeline">
            <ol className="pipeline-list">
              <li>Strict JSON parse and fixed-schema Pydantic validation; invalid output gets one bounded repair retry.</li>
              <li>Exact substring check after whitespace normalization only; no fuzzy span matching.</li>
              <li>Light value consistency (dates, amounts, companies, relief cues); ungrounded or contradictory items rejected.</li>
              <li>No free-form decisions, legal conclusions, or auto-rejection; evidence is assistive and experimental.</li>
            </ol>
          </Panel>
        </div>
      </div>
    </div>
  );
}
