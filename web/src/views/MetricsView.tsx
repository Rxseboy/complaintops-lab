import { useMemo, useState } from 'react';
import type { AggregateData } from '../types';
import { asNum, asObj, asStr, ciText, dec, int, labelize, pct, signed } from '../lib/format';
import { firstNumber, gateEntries, measuredSummary } from '../lib/gates';
import { Badge, EmptyState, Metric, Panel, SectionHeader, StatusBadge } from '../components/Ui';
import { ReliabilityChart, RiskCoverageChart } from '../components/Charts';

export function MetricsView({ aggregate }: { aggregate: AggregateData }) {
  const ml = asObj(aggregate.metrics.ml);
  const models = asObj(ml.models);
  const primaryName = asStr(ml.primary_model, 'M1_gbdt_company_aware');
  const primary = asObj(models[primaryName]);
  const primaryTest = asObj(primary.test);
  const cal = asObj(asObj(aggregate.metrics.calibration).primary);
  const calTest = asObj(cal.test_calibrated);
  const calGate = asObj(cal.gate_g7);
  const ai = asObj(asObj(aggregate.metrics.ai).narrative_ai);
  const aiHead = asObj(ai.minilm_head);
  const aiTest = asObj(aiHead.test_calibrated);
  const aiRaw = asObj(aiHead.test_raw_uncalibrated);
  const tfidf = asObj(ai.tfidf_reference);
  const boot = asObj(aggregate.metrics.bootstrap);
  const bootMl = asObj(boot.ml);
  const bootAi = asObj(boot.ai);
  const g3a = asObj(bootMl.g3a_best_ml_vs_prevalence);
  const g3b = asObj(bootMl.g3b_best_ml_vs_rule);
  const g4a = asObj(bootAi.g4a_minilm_head_vs_tfidf);
  const ablations = asObj(aggregate.metrics.ablations);
  const gold = asObj(aggregate.metrics.gold);
  const gold6 = asObj(gold.g6);
  const uncalEce = firstNumber(cal, ['candidates', 'identity', 'ece_equal_width_val']);
  const gates = useMemo(() => gateEntries(aggregate.gates), [aggregate.gates]);
  const mlCurves = asObj(asObj(aggregate.curves.ml_curves).primary);
  const aiCurves = asObj(asObj(aggregate.curves.ai_curves).minilm_head);
  const reliability = Object.keys(mlCurves).length ? mlCurves : aiCurves;

  const sliceNames = useMemo(
    () => Object.keys(aggregate.slices).filter((k) => k.startsWith('slices_')).sort(),
    [aggregate.slices],
  );
  const [sliceName, setSliceName] = useState(sliceNames[0] ?? '');
  const activeSliceName = sliceNames.includes(sliceName) ? sliceName : (sliceNames[0] ?? '');
  const [dimension, setDimension] = useState('all');
  const sliceRows = useMemo(() => aggregate.slices[activeSliceName] ?? [], [aggregate.slices, activeSliceName]);
  const dimensions = useMemo(
    () => Array.from(new Set(sliceRows.map((r) => asStr(r.dimension)))).sort(),
    [sliceRows],
  );
  const activeDimension = dimensions.includes(dimension) ? dimension : 'all';
  const visibleSlices = sliceRows.filter((r) => activeDimension === 'all' || asStr(r.dimension) === activeDimension);

  const modelRows = (() => {
    const rows: {
      key: string;
      track: string;
      name: string;
      prAuc: unknown;
      rocAuc: unknown;
      recall10: unknown;
      precision10: unknown;
      brier: unknown;
      threshold: unknown;
    }[] = [];
    for (const [key, raw] of Object.entries(models)) {
      const m = asObj(raw);
      const test = asObj(m.test);
      rows.push({
        key,
        track: asStr(m.cohort, 'structured'),
        name: key,
        prAuc: test.pr_auc,
        rocAuc: test.roc_auc,
        recall10: test.recall_at_top10,
        precision10: test.precision_at_top10,
        brier: test.brier_skill,
        threshold: test.threshold,
      });
    }
    rows.push({
      key: 'MiniLM+logistic head (AI fallback)',
      track: 'narrative_ai',
      name: 'MiniLM+logistic head (AI fallback)',
      prAuc: Object.keys(aiTest).length ? aiTest.pr_auc : aiRaw.pr_auc,
      rocAuc: Object.keys(aiTest).length ? aiTest.roc_auc : aiRaw.roc_auc,
      recall10: aiTest.recall_at_top10,
      precision10: aiTest.precision_at_top10,
      brier: aiTest.brier_skill,
      threshold: aiHead.threshold_on_validation,
    });
    rows.push({
      key: 'TF-IDF + logistic (reference)',
      track: 'narrative_reference',
      name: 'TF-IDF + logistic (reference)',
      prAuc: tfidf.test_pr_auc,
      rocAuc: undefined,
      recall10: undefined,
      precision10: undefined,
      brier: undefined,
      threshold: undefined,
    });
    return rows;
  })();

  const ablationGroups = Object.entries(ablations).map(([group, val]) => [group, asObj(val)] as const);

  return (
    <div>
      <SectionHeader
        eyebrow="04 · Metrics & Calibration"
        title="Measured held-out performance, including what failed."
        lead="Every number below comes from saved artifacts on the frozen primary group-disjoint test split. Calibration, threshold, and model selection used validation only; test was scored once. Negative ablations are shown alongside positive results."
      />

      <div className="metric-grid metric-grid-wide">
        <Metric
          label="Primary test PR-AUC"
          value={dec(primaryTest.pr_auc, 4)}
          note={`${primaryName} · prevalence ${pct(primaryTest.positive_rate)} · ROC-AUC ${dec(primaryTest.roc_auc, 3)}`}
          tone="accent"
        />
        <Metric
          label="Recall@top 10% / lift"
          value={`${pct(primaryTest.recall_at_top10, 1)} / ${dec(primaryTest.lift_at_top10, 2)}×`}
          note={`Precision@top 10% ${pct(primaryTest.precision_at_top10, 1)} · recall@top 5% ${pct(primaryTest.recall_at_top5, 1)}`}
        />
        <Metric
          label="Test ECE (calibrated)"
          value={dec(calTest.ece_equal_width, 4)}
          note={`Equal-width; identity ${dec(uncalEce, 4)} · relative reduction ${pct(cal.ece_relative_reduction_vs_uncalibrated, 1)}`}
          tone={asNum(calTest.ece_equal_width) <= 0.05 ? 'good' : 'bad'}
        />
        <Metric
          label="Brier skill (calibrated)"
          value={dec(calGate.brier_skill_calibrated, 3)}
          note={`Selective-error improvement @80% coverage ${pct(calGate.relative_selective_error_improvement_80, 1)} · target ≥15%`}
          tone={asNum(calGate.brier_skill_calibrated) > 0 && asNum(calGate.relative_selective_error_improvement_80) >= 0.15 ? 'good' : 'bad'}
        />
        <Metric
          label="G3 Δ PR-AUC vs prevalence"
          value={signed(asNum(asObj(asObj(g3a.delta)).mean), 4)}
          note={`95% CI ${ciText(asObj(g3a.delta).ci_low, asObj(g3a.delta).ci_high, 4)} · raw p ${dec(asNum(asObj(g3a.delta).p_value_two_sided), 4)}`}
          tone="good"
        />
        <Metric
          label="G4a Δ vs TF-IDF (MiniLM head)"
          value={signed(asNum(asObj(g4a.delta).mean), 4)}
          note={`95% CI ${ciText(asObj(g4a.delta).ci_low, asObj(g4a.delta).ci_high, 4)} · negative result: AI narrative advantage not demonstrated`}
          tone={asNum(asObj(g4a.delta).mean) > 0 ? 'good' : 'bad'}
        />
      </div>

      {Object.keys(g3a).length > 0 || Object.keys(g3b).length > 0 ? (
        <Panel title="Pre-registered primary comparisons" subtitle="Group-level paired bootstrap (1,000 resamples, seed 20251231), 95% percentile CIs; Holm correction across m=4 primary hypotheses.">
          <div className="table-wrap">
            <table className="data-table compact">
              <thead>
                <tr>
                  <th scope="col">Comparison</th>
                  <th scope="col">Δ metric</th>
                  <th scope="col">95% CI</th>
                  <th scope="col">p (two-sided)</th>
                  <th scope="col">Resamples / groups</th>
                  <th scope="col">Verdict</th>
                </tr>
              </thead>
              <tbody>
                {[
                  { name: 'G3a · best ML structured vs prevalence', data: g3a, threshold: '+0.03 PR-AUC' },
                  { name: 'G3b · best ML structured vs empirical rule', data: g3b, threshold: '+0.03 PR-AUC' },
                  { name: 'G4a · MiniLM head vs TF-IDF + logistic', data: g4a, threshold: '+0.02 PR-AUC' },
                ].map((row) => {
                  const d = asObj(row.data.delta);
                  const mean = asNum(d.mean);
                  const lo = asNum(d.ci_low);
                  const isOk = mean > 0 && lo > 0;
                  return (
                    <tr key={row.name}>
                      <td>
                        {row.name}
                        <div className="subline">threshold {row.threshold}</div>
                      </td>
                      <td className="num">{signed(mean, 4)}</td>
                      <td className="num">{ciText(d.ci_low, d.ci_high, 4)}</td>
                      <td className="num">{dec(asNum(d.p_value_two_sided), 4)}</td>
                      <td className="num">
                        {int(row.data.n_resamples)} / {int(row.data.n_groups)}
                      </td>
                      <td>
                        <Badge tone={isOk ? 'low' : 'high'}>{isOk ? 'CI excludes 0' : 'NO advantage / includes 0'}</Badge>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className="fine-print">
            G3 passes: structured GBDT is far above prevalence and empirical-rule baselines. G4a fails: the frozen MiniLM + logistic
            fallback scores below TF-IDF + logistic on the narrative cohort (raw PR-AUC 0.4522 vs TF-IDF raw 0.4880; calibrated MiniLM 0.4443; raw paired Δ PR-AUC {signed(asNum(asObj(g4a.delta).mean), 4)}, CI{' '}
            {ciText(asObj(g4a.delta).ci_low, asObj(g4a.delta).ci_high, 4)}). AI therefore remains assistive duplicate/evidence tooling;
            no AI narrative advantage is claimed. DistilBERT fine-tuning was not run within the CPU timebox (registered fallback).
          </p>
        </Panel>
      ) : null}

      <Panel title="Gate ledger G1–G9" subtitle="Computed by scripts/evaluate.py from saved artifacts only. PASS / PARTIAL / FAIL are reported verbatim." data-testid="gate-ledger">
        {gates.length === 0 ? (
          <EmptyState title="Gate ledger not generated yet">Run scripts/evaluate.py to compute gates.json.</EmptyState>
        ) : (
          <div className="table-wrap">
            <table className="data-table gate-table">
              <thead>
                <tr>
                  <th scope="col">Gate</th>
                  <th scope="col">Status</th>
                  <th scope="col">Frozen requirement</th>
                  <th scope="col">Measured snapshot</th>
                  <th scope="col">Evidence</th>
                </tr>
              </thead>
              <tbody>
                {gates.map((g) => (
                  <tr key={g.id} data-testid={`gate-${g.id}`}>
                    <td>
                      <strong>{g.id}</strong>
                    </td>
                    <td>
                      <StatusBadge status={g.status} />
                    </td>
                    <td className="req-cell">{g.requirement || '—'}</td>
                    <td>
                      <div>{measuredSummary(g.measured)}</div>
                      <details>
                        <summary>Measured JSON</summary>
                        <pre className="json-pre">{JSON.stringify(g.measured, null, 2)}</pre>
                      </details>
                    </td>
                    <td className="evidence-cell">
                      {g.evidence.map((p) => (
                        <code key={p}>{p}</code>
                      ))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      <Panel title="Model comparison (test split)" subtitle="Primary structured model highlighted. Narrative models evaluated on the narrative-bearing cohort (n≈38k), structured on all binary-label test rows (n≈493k)." data-testid="model-comparison">
        <div className="table-wrap">
          <table className="data-table compact">
            <thead>
              <tr>
                <th scope="col">Model / variant</th>
                <th scope="col">Cohort</th>
                <th scope="col">PR-AUC</th>
                <th scope="col">ROC-AUC</th>
                <th scope="col">Recall@10%</th>
                <th scope="col">Precision@10%</th>
                <th scope="col">Brier skill</th>
                <th scope="col">Threshold</th>
              </tr>
            </thead>
            <tbody>
              {modelRows.map((row) => (
                <tr key={row.key} className={row.key === primaryName ? 'primary-row' : ''}>
                  <td>
                    {row.name}
                    {row.key === primaryName ? <Badge tone="info">Primary</Badge> : null}
                  </td>
                  <td>{labelize(row.track)}</td>
                  <td className="num">{dec(row.prAuc, 4)}</td>
                  <td className="num">{dec(row.rocAuc, 3)}</td>
                  <td className="num">{row.recall10 === undefined ? '—' : pct(row.recall10, 1)}</td>
                  <td className="num">{row.precision10 === undefined ? '—' : pct(row.precision10, 1)}</td>
                  <td className="num">{row.brier === undefined ? '—' : dec(row.brier, 3)}</td>
                  <td className="num">{row.threshold === undefined ? '—' : dec(row.threshold, 2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="fine-print">
          B0 prevalence predicts the train positive rate; B1 empirical rule backs off smoothly on Product + Issue; B2 exact-hash
          lookup has zero known hashes on the primary test by group-disjoint split design. Company-aware variants include company
          identity as an intake feature; company-agnostic variants drop it. Company identity is never a public ranking.
        </p>
      </Panel>

      <div className="two-col chart-grid">
        <Panel title="Calibration" subtitle="Reliability diagram and calibration-bin diagnostics; isotonic fit on validation only.">
          <ReliabilityChart
            calibrated={reliability.reliability_calibrated}
            uncalibrated={reliability.reliability_uncalibrated}
          />
          <p className="fine-print">
            Calibrator selected on validation ECE from identity, Platt, isotonic, and temperature candidates: {labelize(asStr(cal.selected))}.
            Test equal-width ECE {dec(calTest.ece_equal_width, 4)}, equal-mass ECE {dec(calTest.ece_equal_mass, 4)}, Brier{' '}
            {dec(calTest.brier, 4)}, Brier skill {dec(calTest.brier_skill, 3)}. Test equal-width ECE vs uncalibrated is{' '}
            {pct(cal.ece_relative_reduction_vs_uncalibrated, 1)} relative reduction.
          </p>
        </Panel>
        <Panel title="Risk–coverage" subtitle="Selective error when retaining only the most confident share of test rows.">
          <RiskCoverageChart raw={reliability.risk_coverage_calibrated} />
          <p className="fine-print">
            At 80% coverage, selective error improves {pct(calGate.relative_selective_error_improvement_80, 1)} relative to
            full-coverage error (gate G7 target ≥15%).             {labelize(asStr(aiHead.calibrator, 'isotonic'))} calibration
            for AI head is reported separately; G4a already shows the AI head underperforms TF-IDF.
          </p>
        </Panel>
      </div>

      <div className="two-col">
        <Panel title="Ablations A1–A9" subtitle="All pre-registered ablations, including null and negative results.">
          {ablationGroups.length === 0 ? (
            <EmptyState title="No ablations recorded" />
          ) : (
            <div className="ablation-groups">
              {ablationGroups.map(([group, items]) => (
                <div className="ablation-group" key={group}>
                  <h3>{group.toUpperCase()}</h3>
                  {Object.entries(items).map(([key, value]) => (
                    <details key={key} className="ablation-item">
                      <summary>
                        <strong>{key}</strong>{' '}
                        <span className="muted">
                          {typeof value === 'object' && value !== null
                            ? Object.entries(asObj(value))
                                .slice(0, 2)
                                .map(([k, v]) => `${k.replace(/_/g, ' ')} ${typeof v === 'number' ? dec(v, 4) : asStr(v)}`)
                                .join(' · ')
                            : asStr(value)}
                        </span>
                      </summary>
                      <pre className="json-pre">{JSON.stringify(value, null, 2)}</pre>
                    </details>
                  ))}
                </div>
              ))}
            </div>
          )}
        </Panel>

        <Panel title="AI evidence extraction summary" subtitle="Local quantized Qwen2.5-1.5B-Instruct on a gold sample; rule-assisted single-annotator reference.">
          <div className="stat-list">
            <div>
              <span className="stat-label">Gold set size</span>
              <strong>{int(gold6.gold_set_size)}</strong>
            </div>
            <div>
              <span className="stat-label">Schema validity</span>
              <strong>{pct(gold6.schema_valid_rate, 1)}</strong>
            </div>
            <div>
              <span className="stat-label">Field micro-F1 / grounding / unsupported</span>
              <strong>
                {dec(gold6.field_micro_f1, 3)} / {pct(gold6.span_grounding_rate, 1)} / {pct(gold6.unsupported_rate, 1)}
              </strong>
            </div>
            <div>
              <span className="stat-label">Latency p50 / p95</span>
              <strong>
                {dec(asNum(asObj(gold6.latency_ms).p50) / 1000, 1)} s / {dec(asNum(asObj(gold6.latency_ms).p95) / 1000, 1)} s
              </strong>
            </div>
            <div>
              <span className="stat-label">Regex baseline micro-F1 (shared-rule caveat)</span>
              <strong>{dec(asObj(gold.regex_baseline).field_micro_f1, 3)}</strong>
            </div>
            <div>
              <span className="stat-label">A6 LLM fields ablation</span>
              <strong>{labelize(asStr(asObj(asObj(ablations.ai).A6_llm_fields).status, 'not run'))}</strong>
            </div>
          </div>
          <p className="fine-print">
            Extraction fields are not used in triage scores (G4b not evaluated). Any schema/grounding/F1 shortfall is reported in the
            gate ledger above; the evidence card is experimental.
          </p>
        </Panel>
      </div>

      <Panel
        title="Slice diagnostics"
        subtitle="Per-slice PR-AUC with 95% bootstrap CIs; slices with n < 30 are suppressed and carry no metric claim."
        actions={
          <div className="slice-controls">
            <label className="field inline-field">
              <span>Dataset</span>
              <select value={activeSliceName} onChange={(e) => setSliceName(e.target.value)} aria-label="Select slice dataset">
                {sliceNames.map((n) => (
                  <option key={n} value={n}>
                    {labelize(n.replace('slices_', ''))}
                  </option>
                ))}
              </select>
            </label>
            <label className="field inline-field">
              <span>Dimension</span>
              <select value={activeDimension} onChange={(e) => setDimension(e.target.value)} aria-label="Filter slice dimension">
                <option value="all">All dimensions</option>
                {dimensions.map((d) => (
                  <option key={d} value={d}>
                    {labelize(d)}
                  </option>
                ))}
              </select>
            </label>
          </div>
        }
        data-testid="slice-table"
      >
        {visibleSlices.length === 0 ? (
          <EmptyState title="No slice rows for this selection" />
        ) : (
          <div className="table-wrap slice-wrap">
            <table className="data-table compact">
              <thead>
                <tr>
                  <th scope="col">Dimension</th>
                  <th scope="col">Slice</th>
                  <th scope="col">n</th>
                  <th scope="col">Prevalence</th>
                  <th scope="col">PR-AUC</th>
                  <th scope="col">95% CI</th>
                  <th scope="col">Recall@10%</th>
                  <th scope="col">Note</th>
                </tr>
              </thead>
              <tbody>
                {visibleSlices.map((row, i) => {
                  const suppressed = Boolean(row.suppressed);
                  return (
                    <tr key={`${asStr(row.dimension)}-${asStr(row.slice)}-${i}`} className={suppressed ? 'suppressed-row' : ''}>
                      <td>{labelize(asStr(row.dimension))}</td>
                      <td>{asStr(row.slice)}</td>
                      <td className="num">{int(row.n)}</td>
                      <td className="num">{suppressed ? '—' : pct(row.prevalence, 1)}</td>
                      <td className="num">{suppressed ? 'suppressed' : dec(row.pr_auc, 3)}</td>
                      <td className="num">{suppressed ? '—' : ciText(row.ci_low, row.ci_high, 3)}</td>
                      <td className="num">{suppressed ? '—' : pct(row.recall_at_top10, 1)}</td>
                      <td>{asStr(row.worst_gap_note, '')}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
        <p className="fine-print">
          Slices cover product, company group (top-3 bureaus / other top-10 / rest), state, channel, tags, narrative length, redaction,
          duplicate flag, month, and split where applicable. Slice gaps are diagnostics; they are not evidence of company wrongdoing
          or merit. Primary group-disjoint results are reported separately from the secondary temporal-all December evaluation.
        </p>
      </Panel>
    </div>
  );
}
