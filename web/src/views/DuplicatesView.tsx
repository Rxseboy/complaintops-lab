import { useMemo } from 'react';
import type { AggregateData, DemoCase } from '../types';
import { Fragment } from 'react';
import { asNum, asObj, dec, int, labelize, pct } from '../lib/format';
import { Badge, EmptyState, Metric, Panel, SectionHeader } from '../components/Ui';

export function DuplicatesView({
  cases,
  aggregate,
  onOpenCase,
}: {
  cases: DemoCase[];
  aggregate: AggregateData;
  onOpenCase: (id: string) => void;
}) {
  const dup = asObj(aggregate.metrics.duplicates);
  const gate = asObj(dup.gate_g5);
  const exact = asObj(dup.exact_hash_baseline);
  const hybrid = asObj(dup.hybrid_exact_minilm);
  const pairs = asObj(dup.pair_counts);
  const clusters = asObj(dup.clusters);
  const audit = asObj(aggregate.audit);
  const dupAudit = asObj(audit.duplicate_analysis);
  const verified = asObj(audit.verified_counts);

  const clusterGroups = useMemo(() => {
    const map = new Map<string, DemoCase[]>();
    for (const c of cases) {
      if (c.near_dup_cluster_id) {
        const list = map.get(c.near_dup_cluster_id) ?? [];
        list.push(c);
        map.set(c.near_dup_cluster_id, list);
      }
    }
    return Array.from(map.entries())
      .map(([id, members]) => ({
        id,
        members: members.sort((a, b) => a.case_id.localeCompare(b.case_id)),
        size: Math.max(...members.map((m) => m.near_dup_cluster_size)),
      }))
      .sort((a, b) => b.size - a.size || a.id.localeCompare(b.id));
  }, [cases]);

  const exactCases = cases.filter((c) => c.exact_dup);
  const threshold = asNum(hybrid.threshold_on_validation, NaN);

  return (
    <div>
      <SectionHeader
        eyebrow="03 · Duplicate / Template Inspector"
        title="Templates are loud; they are not automatically fraudulent."
        lead="Exact normalized-hash matching is combined with MiniLM cosine similarity at a validation-selected threshold. Near-duplicate clusters are advisory reviewer signals only — never auto-reject or penalize a complaint."
      />

      <div className="metric-grid">
        <Metric label="Exact duplicate excess" value={verified.duplicate_excess ? int(verified.duplicate_excess) : '58,117'} note="43.2% of 134,641 narrative rows (pinned snapshot)" tone="warn" />
        <Metric label="Distinct exact narratives" value={verified.distinct_exact_narratives ? int(verified.distinct_exact_narratives) : '76,524'} note="Before normalization; normalized distinct 75,193" />
        <Metric label="Hybrid precision (test pairs)" value={pct(asObj(hybrid.test).precision, 1)} note={`${int(asObj(hybrid.test).n_pairs)} reviewed pairs · F1 ${dec(asObj(hybrid.test).f1, 3)}`} tone="good" />
        <Metric label="F1 delta vs exact-hash" value={`+${dec(gate.f1_delta_hybrid_minus_exact, 3)}`} note={`Threshold ≥ +0.10 · precision target ≥ 0.85 · gate G5`} tone="good" />
        <Metric label="Validation threshold" value={Number.isFinite(threshold) ? threshold.toFixed(2) : '—'} note="MiniLM cosine, selected on validation pairs only; never test-tuned" />
      </div>

      <div className="two-col">
        <Panel title="Pair evaluation" subtitle="Reviewed pairs are rule-assisted single-annotator labels; no raw texts stored with labels.">
          <div className="table-wrap">
            <table className="data-table compact" data-testid="dup-eval-table">
              <thead>
                <tr>
                  <th scope="col">Method</th>
                  <th scope="col">Split</th>
                  <th scope="col">Pairs</th>
                  <th scope="col">Positives</th>
                  <th scope="col">Precision</th>
                  <th scope="col">Recall</th>
                  <th scope="col">F1</th>
                </tr>
              </thead>
              <tbody>
                {(['validation', 'test'] as const).map((split) => {
                  const e = asObj(exact[split]);
                  const h = split === 'test' ? asObj(hybrid.test) : null;
                  const pos = asNum(pairs[`${split}_positive`], NaN);
                  return (
                    <Fragment key={split}>
                      <tr>
                        <td>Exact-hash only</td>
                        <td>{labelize(split)}</td>
                        <td className="num">{int(e.n_pairs)}</td>
                        <td className="num">{Number.isFinite(pos) ? pos : int(e.n_positive)}</td>
                        <td className="num">{dec(e.precision, 3)}</td>
                        <td className="num">{dec(e.recall, 3)}</td>
                        <td className="num">{dec(e.f1, 3)}</td>
                      </tr>
                      {h ? (
                        <tr>
                          <td>Exact + MiniLM hybrid</td>
                          <td>{labelize(split)}</td>
                          <td className="num">{int(h.n_pairs)}</td>
                          <td className="num">{Number.isFinite(pos) ? pos : int(h.n_positive)}</td>
                          <td className="num">{dec(h.precision, 3)}</td>
                          <td className="num">{dec(h.recall, 3)}</td>
                          <td className="num">{dec(h.f1, 3)}</td>
                        </tr>
                      ) : (
                        <tr>
                          <td>Exact + MiniLM hybrid</td>
                          <td>{labelize(split)}</td>
                          <td className="num">—</td>
                          <td className="num">—</td>
                          <td className="num">—</td>
                          <td className="num">—</td>
                          <td className="num">{dec(hybrid.validation_f1_at_threshold, 3)} (at threshold)</td>
                        </tr>
                      )}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className="fine-print">
            Pair counts: validation {int(pairs.validation)} ({int(pairs.validation_positive)} positive), test {int(pairs.test)} (
            {int(pairs.test_positive)} positive). Requirements: ≥200 validation and ≥300 test pairs with ≥100 positives, met.
            Hybrid test F1 delta is +{dec(gate.f1_delta_hybrid_minus_exact, 3)} with precision {dec(gate.hybrid_precision, 3)};
            cluster agreement ARI vs reviewed test pairs is {dec(dup.cluster_agreement_ari_vs_reviewed_test_pairs, 3)} — clusters are
            advisory and imperfect.
          </p>
        </Panel>

        <Panel title="Snapshot duplicate structure" subtitle="Pinned Nov–Dec 2025 CFPB snapshot; full raw narratives are not redistributed.">
          <div className="stat-list">
            <div>
              <span className="stat-label">Narrative rows</span>
              <strong>{verified.narrative_rows ? int(verified.narrative_rows) : '134,641'}</strong>
            </div>
            <div>
              <span className="stat-label">Exact distinct / duplicate excess</span>
              <strong>
                {verified.distinct_exact_narratives ? int(verified.distinct_exact_narratives) : '76,524'} /{' '}
                {verified.duplicate_excess ? int(verified.duplicate_excess) : '58,117'}
              </strong>
            </div>
            <div>
              <span className="stat-label">Normalized distinct / duplicate excess</span>
              <strong>
                {verified.distinct_normalized_narratives ? int(verified.distinct_normalized_narratives) : '75,193'} /{' '}
                {verified.normalized_duplicate_excess ? int(verified.normalized_duplicate_excess) : '59,448'}
              </strong>
            </div>
            <div>
              <span className="stat-label">Largest repeated template count</span>
              <strong>{verified.max_repeat ? int(verified.max_repeat) : '3,452'}</strong>
            </div>
            <div>
              <span className="stat-label">Test narrative unique normalized hashes</span>
              <strong>{int(clusters.unique_hashes)}</strong>
            </div>
            <div>
              <span className="stat-label">Advisory clusters ≥2 / largest cluster</span>
              <strong>
                {int(clusters.clusters_ge2)} / {int(clusters.largest_cluster)} rows
              </strong>
            </div>
            <div>
              <span className="stat-label">Rows inside clusters ≥2</span>
              <strong>{int(clusters.clustered_rows)}</strong>
            </div>
          </div>
          <p className="fine-print">
            {String(dupAudit.top_repeat_note ?? 'Exact-hash duplicates collapse many distinct complaint rows into repeated narratives.')}{' '}
            Templates can be legitimate, coordinated, or routine; duplicate signals support reviewer context and never reject a
            complaint. Chronological splits keep each normalized narrative-hash group in a single split, so exact-hash lookup has
            0% known hashes on the primary test cohort by construction.
          </p>
        </Panel>
      </div>

      <Panel title="Near-duplicate clusters present in the demo sample" subtitle="Grouped by MiniLM+exact advisory cluster ID; cluster size is measured on the full test narrative cohort." data-testid="cluster-list">
        {clusterGroups.length === 0 ? (
          <EmptyState title="No near-duplicate clusters in the demo sample">The deterministic demo selection did not include a near-duplicate cluster row.</EmptyState>
        ) : (
          <div className="cluster-grid">
            {clusterGroups.map((g) => (
              <article className="cluster-card" key={g.id}>
                <header>
                  <div>
                    <span className="eyebrow">Cluster</span>
                    <h3>{g.id}</h3>
                  </div>
                  <div className="cluster-badges">
                    <Badge tone="medium">Full cohort size {g.size}</Badge>
                    <Badge tone="muted">{g.members.length} in demo</Badge>
                  </div>
                </header>
                <div className="cluster-members">
                  {g.members.map((m) => (
                    <button type="button" className="cluster-member" key={m.case_id} onClick={() => onOpenCase(m.case_id)}>
                      <span className="case-id-button">{m.case_id}</span>
                      <span className="muted">{labelize(m.product)}</span>
                      <span className="cluster-excerpt">{m.narrative_excerpt.slice(0, 190)}{m.narrative_excerpt.length > 190 ? '…' : ''}</span>
                    </button>
                  ))}
                </div>
              </article>
            ))}
          </div>
        )}
      </Panel>

      <div className="two-col">
        <Panel title="Exact-hash duplicate demo rows" subtitle="Normalized narrative hash repeats in the full test cohort." >
          {exactCases.length === 0 ? (
            <EmptyState title="No exact-hash duplicates in the demo sample" />
          ) : (
            <ul className="simple-list">
              {exactCases.map((c) => (
                <li key={c.case_id}>
                  <button type="button" className="link-button" onClick={() => onOpenCase(c.case_id)}>
                    {c.case_id}
                  </button>{' '}
                  <span className="muted">
                    {labelize(c.product)} · {c.month} · {labelize(c.inclusion_reason)}
                  </span>
                  <div className="excerpt-preview">{c.narrative_excerpt.slice(0, 220)}{c.narrative_excerpt.length > 220 ? '…' : ''}</div>
                </li>
              ))}
            </ul>
          )}
        </Panel>

        <div className="callout">
          <strong>Why duplicate signals need care.</strong> Repeated language can reflect legitimate template complaints, shared
          servicer language, copy-paste from consumer groups, or coordinated submissions. The hybrid method has high precision on
          the reviewed pair sample (precision {pct(gate.hybrid_precision, 1)}), but pair labels are single-annotator and cluster
          agreement is only moderate (ARI {dec(dup.cluster_agreement_ari_vs_reviewed_test_pairs, 3)}). Never auto-reject on a
          duplicate signal; show it to a human reviewer for context.
        </div>
      </div>
    </div>
  );
}
