import { useMemo, useState } from 'react';
import type { AggregateData, DemoCase } from '../types';
import { asObj, dec, labelize, pct, productShort, riskLabel } from '../lib/format';
import { Badge, EmptyState, Metric, Panel, SectionHeader } from '../components/Ui';
import { CaseDetail } from '../components/CaseDetail';

const ALL = 'all';

export function TriageView({
  cases,
  aggregate,
  selectedId,
  onSelect,
  onOpenEvidence,
  onOpenDuplicates,
}: {
  cases: DemoCase[];
  aggregate: AggregateData;
  selectedId: string | null;
  onSelect: (id: string) => void;
  onOpenEvidence: (id: string) => void;
  onOpenDuplicates: () => void;
}) {
  const [query, setQuery] = useState('');
  const [product, setProduct] = useState(ALL);
  const [companyGroup, setCompanyGroup] = useState(ALL);
  const [state, setState] = useState(ALL);
  const [band, setBand] = useState(ALL);
  const [dup, setDup] = useState(ALL);
  const [sort, setSort] = useState('prob_desc');

  const products = useMemo(() => Array.from(new Set(cases.map((c) => c.product))).sort(), [cases]);
  const states = useMemo(
    () => Array.from(new Set(cases.map((c) => c.state).filter((s): s is string => Boolean(s)))).sort(),
    [cases],
  );
  const companyGroups = useMemo(() => Array.from(new Set(cases.map((c) => c.company_group))).sort(), [cases]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const rows = cases.filter((c) => {
      if (product !== ALL && c.product !== product) return false;
      if (companyGroup !== ALL && c.company_group !== companyGroup) return false;
      if (state !== ALL && (c.state ?? '') !== state) return false;
      if (band !== ALL && c.risk_band !== band) return false;
      if (dup === 'exact' && !c.exact_dup) return false;
      if (dup === 'near' && !c.near_dup_cluster_id) return false;
      if (dup === 'any' && !c.exact_dup && !c.near_dup_cluster_id) return false;
      if (dup === 'none' && (c.exact_dup || c.near_dup_cluster_id)) return false;
      if (q) {
        const hay = [c.case_id, c.product, c.sub_product ?? '', c.issue, c.sub_issue ?? '', c.state ?? '', c.narrative_excerpt]
          .join(' ')
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    const sorted = [...rows];
    sorted.sort((a, b) => {
      if (sort === 'prob_desc') return b.relief_probability - a.relief_probability || a.case_id.localeCompare(b.case_id);
      if (sort === 'prob_asc') return a.relief_probability - b.relief_probability || a.case_id.localeCompare(b.case_id);
      if (sort === 'day_asc') return a.month.localeCompare(b.month) || a.day_of_month - b.day_of_month || a.case_id.localeCompare(b.case_id);
      if (sort === 'day_desc') return b.month.localeCompare(a.month) || b.day_of_month - a.day_of_month || a.case_id.localeCompare(b.case_id);
      if (sort === 'product') return productShort(a.product).localeCompare(productShort(b.product)) || a.case_id.localeCompare(b.case_id);
      return a.case_id.localeCompare(b.case_id);
    });
    return sorted;
  }, [cases, query, product, companyGroup, state, band, dup, sort]);

  const selected =
    filtered.find((c) => c.case_id === selectedId) ??
    filtered[0] ??
    cases.find((c) => c.case_id === selectedId) ??
    cases[0];
  const counts = aggregate.demo_counts;
  const reset = () => {
    setQuery('');
    setProduct(ALL);
    setCompanyGroup(ALL);
    setState(ALL);
    setBand(ALL);
    setDup(ALL);
    setSort('prob_desc');
  };
  const filteredHigh = filtered.filter((c) => c.risk_band === 'high').length;

  return (
    <div>
      <SectionHeader
        eyebrow="01 · Triage Workbench"
        title="Which complaints should a reviewer read first?"
        lead="Explore 100 redacted, precomputed held-out test-cohort examples. Sort by calibrated historical relief probability, filter intake fields, and inspect the evidence behind each case. Scores are historical associations on a frozen CFPB snapshot — decision support for human reviewers only."
      />

      <div className="metric-grid">
        <Metric label="Demo cases" value={cases.length} note={`${counts.narrative} with narrative · seed ${aggregate.generated_at.slice(0, 10)} export`} />
        <Metric label="High risk band" value={counts.risk_band.high ?? 0} note="Calibrated score ≥ 0.66 (demo quota)" tone="bad" />
        <Metric label="Medium risk band" value={counts.risk_band.medium ?? 0} note="Score [0.33, 0.66)" tone="warn" />
        <Metric label="Low risk band" value={counts.risk_band.low ?? 0} note="Score < 0.33" tone="good" />
        <Metric label="Filtered high band" value={filteredHigh} note={`${filtered.length} of ${cases.length} cases match filters`} tone="accent" />
      </div>

      <Panel className="filter-panel" title="Filters & sort" subtitle="Filters apply to the local redacted demo JSON; no server calls.">
        <div className="filter-grid">
          <label className="field field-wide">
            <span>Search case, product, issue, excerpt</span>
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="e.g. credit report, billing, demo-042"
              aria-label="Search demo cases"
            />
          </label>
          <label className="field">
            <span>Product</span>
            <select value={product} onChange={(e) => setProduct(e.target.value)} aria-label="Filter by product">
              <option value={ALL}>All products</option>
              {products.map((p) => (
                <option key={p} value={p}>
                  {productShort(p)}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Company group</span>
            <select value={companyGroup} onChange={(e) => setCompanyGroup(e.target.value)} aria-label="Filter by company group">
              <option value={ALL}>All company groups</option>
              {companyGroups.map((g) => (
                <option key={g} value={g}>
                  {labelize(g)}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>State</span>
            <select value={state} onChange={(e) => setState(e.target.value)} aria-label="Filter by state">
              <option value={ALL}>All states</option>
              {states.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Risk band</span>
            <select value={band} onChange={(e) => setBand(e.target.value)} aria-label="Filter by risk band">
              <option value={ALL}>All bands</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </label>
          <label className="field">
            <span>Duplicate status</span>
            <select value={dup} onChange={(e) => setDup(e.target.value)} aria-label="Filter by duplicate status">
              <option value={ALL}>Any duplicate status</option>
              <option value="any">Exact or near duplicate</option>
              <option value="exact">Exact hash duplicate</option>
              <option value="near">In near-dup cluster</option>
              <option value="none">Neither flagged</option>
            </select>
          </label>
          <label className="field">
            <span>Sort by</span>
            <select value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Sort demo cases">
              <option value="prob_desc">Probability: high to low</option>
              <option value="prob_asc">Probability: low to high</option>
              <option value="day_desc">Date: newest first</option>
              <option value="day_asc">Date: oldest first</option>
              <option value="product">Product A–Z</option>
              <option value="case">Case ID</option>
            </select>
          </label>
          <div className="filter-reset">
            <button type="button" className="btn" onClick={reset}>
              Reset filters
            </button>
          </div>
        </div>
        <p className="filter-summary" role="status" aria-live="polite">
          Showing <strong>{filtered.length}</strong> of {cases.length} demo cases · high band {filteredHigh}
        </p>
      </Panel>

      <div className="triage-layout">
        <Panel title="Case list" subtitle="Click a row to inspect it. Every case is a historical test-cohort sample, not a live complaint." className="case-list-panel">
          {filtered.length === 0 ? (
            <EmptyState
              title="No demo cases match these filters"
              action={
                <button type="button" className="btn" onClick={reset}>
                  Clear filters
                </button>
              }
            >
              Broadening the product, company-group, state, duplicate, or risk-band filters will bring cases back. No data
              leaves your browser.
            </EmptyState>
          ) : (
            <div className="table-wrap">
              <table className="data-table case-table" data-testid="case-table">
                <thead>
                  <tr>
                    <th scope="col">Case</th>
                    <th scope="col">Product / issue</th>
                    <th scope="col">Score</th>
                    <th scope="col">Band</th>
                    <th scope="col">Historical</th>
                    <th scope="col">Flags</th>
                  </tr>
                </thead>
                <tbody>
                  {filtered.map((c) => (
                    <tr
                      key={c.case_id}
                      className={selected?.case_id === c.case_id ? 'selected-row' : ''}
                      onClick={() => onSelect(c.case_id)}
                      data-testid={`case-row-${c.case_id}`}
                    >
                      <td>
                        <button
                          type="button"
                          className="link-button case-id-button"
                          onClick={(e) => {
                            e.stopPropagation();
                            onSelect(c.case_id);
                          }}
                          aria-pressed={selected?.case_id === c.case_id}
                        >
                          {c.case_id}
                        </button>
                        <div className="subline">
                          {c.state ?? '—'} · {c.month} · {labelize(c.company_group)}
                        </div>
                      </td>
                      <td>
                        <span className="cell-title">{productShort(c.product)}</span>
                        <div className="subline">{c.issue}</div>
                      </td>
                      <td className="num">{pct(c.relief_probability)}</td>
                      <td>
                        <Badge tone={c.risk_band}>{riskLabel(c.risk_band)}</Badge>
                      </td>
                      <td className="num">{c.historical_relief === 1 ? 'Relief' : 'Explanation'}</td>
                      <td>
                        <div className="flag-stack">
                          {c.narrative_available ? <span className="flag flag-narr">Narr</span> : null}
                          {c.exact_dup ? <span className="flag flag-dup">Exact</span> : null}
                          {c.near_dup_cluster_id ? <span className="flag flag-dup">Near</span> : null}
                          {c.llm_evidence ? <span className="flag flag-llm">LLM</span> : null}
                          {c.error_type ? <span className="flag flag-err">Err</span> : null}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>

        <div className="detail-column">
          {selected ? (
            <Panel title="Case detail" subtitle={`Calibration bin empirical rate from full test cohort · threshold ${dec(selected.threshold)}`}>
              <CaseDetail item={selected} onOpenEvidence={onOpenEvidence} onOpenDuplicates={onOpenDuplicates} />
            </Panel>
          ) : (
            <EmptyState title="Select a case">Pick a row from the table to see details.</EmptyState>
          )}
          <div className="callout">
            <strong>Reading these numbers.</strong> The label proxy is company-reported monetary/non-monetary relief vs explanation only.
            A high score is not evidence of merit, wrongdoing, or future company behavior. Calibration bins expose empirical rates
            and sample sizes; low-confidence/abstention flags appear where calibration is weak. Duplicate/template flags never
            auto-reject a complaint.
          </div>
        </div>
      </div>
      {selected ? (
        <div className="selected-meta muted" data-testid="selected-meta">
          Selected {selected.case_id} · included as {labelize(selected.inclusion_reason)} · model {selected.model_version} ·{' '}
          {asObj(selected.calibration_bin).n !== undefined ? `${asObj(selected.calibration_bin).n} rows in calibration bin` : 'no calibration bin'}
        </div>
      ) : null}
    </div>
  );
}
