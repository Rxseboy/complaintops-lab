import type { AggregateData } from '../types';
import { asArr, asNum, asObj, asStr, dec, int, labelize, pct, productShort } from '../lib/format';
import { gateEntries } from '../lib/gates';
import { KeyValue, Metric, Panel, SectionHeader, StatusBadge } from '../components/Ui';

const MODEL_ROWS = [
  {
    role: 'Structured primary',
    name: 'LightGBM GBDT (company-aware)',
    license: 'LightGBM MIT · model artifact JSON/txt, no pickle',
    detail: 'Validation-selected isotonic calibration; threshold 0.34; trained on pinned Nov–Dec 2025 snapshot.',
  },
  {
    role: 'AI narrative fallback',
    name: 'all-MiniLM-L6-v2 + logistic head',
    license: 'Apache-2.0 (sentence-transformers/all-MiniLM-L6-v2)',
    detail: 'Frozen revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41; CPU embed + scikit-learn logistic head; G4a negative vs TF-IDF.',
  },
  {
    role: 'AI narrative requested',
    name: 'DistilBERT fine-tune — not downloaded/not run',
    license: 'Apache-2.0 if used (distilbert-base-uncased)',
    detail: 'Skipped within CPU timebox; registered fallback MiniLM + head used; no fine-tuned checkpoint claimed.',
  },
  {
    role: 'Local extraction LLM',
    name: 'Qwen2.5-1.5B-Instruct GGUF Q4_K_M',
    license: 'Apache-2.0 (Qwen/Qwen2.5-1.5B-Instruct)',
    detail: 'GGUF repo Qwen/Qwen2.5-1.5B-Instruct-GGUF rev 91cad51170dc346986eccefdc2dd33a9da36ead9; CPU llama.cpp; schema + exact-span verification; experimental, not a triage feature.',
  },
  {
    role: 'Duplicate matching',
    name: 'Exact normalized hash + MiniLM cosine hybrid',
    license: 'Apache-2.0 embeddings; stdlib/Python hashing',
    detail: 'Threshold 0.86 chosen on validation pair set only; advisory clusters never auto-reject.',
  },
  {
    role: 'Serving / UI',
    name: 'FastAPI · Nginx · React/Vite static workbench',
    license: 'Python/Node packages per uv.lock & web/package-lock.json (LICENSE ledger)',
    detail: 'Offline CPU Docker images; no pickle deserialization; no external network calls at runtime; demo JSON bundled.',
  },
];

export function CardsView({ aggregate }: { aggregate: AggregateData }) {
  const audit = aggregate.audit;
  const auditObj = asObj(audit);
  const verified = asObj(auditObj.verified_counts);
  const snapshot = asObj(auditObj.snapshot);
  const selection = asObj(auditObj.selection_bias);
  const redaction = asObj(auditObj.redaction);
  const splitAudit = asObj(auditObj.split_audit);
  const concentration = asObj(auditObj.concentration);
  const dup = asObj(asObj(auditObj.duplicate_analysis).exact);
  const dupNorm = asObj(asObj(auditObj.duplicate_analysis).normalized);
  const channel = asArr(selection.by_channel).map(asObj);
  const month = asArr(selection.by_month).map(asObj);
  const splitCounts = asObj(splitAudit.final_group_disjoint_counts);
  const temporal = asObj(splitAudit.secondary_temporal_all_december);
  const pii = asObj(redaction.pii_pattern_counts);
  const gates = gateEntries(aggregate.gates);
  const metrics = aggregate.metrics;
  const cal = asObj(asObj(metrics.calibration).primary);
  const ml = asObj(metrics.ml);
  const primaryName = asStr(ml.primary_model, 'M1_gbdt_company_aware');
  const primaryTest = asObj(asObj(asObj(ml.models)[primaryName]).test);
  const gold = asObj(metrics.gold);
  const goldModel = asObj(gold.model);
  const goldG6 = asObj(gold.g6);
  const licenses = asObj(aggregate.licenses);
  const ledgerSummary = asObj(licenses.summary);
  const ledgerEcosystems = asObj(licenses.ecosystems);
  const licenseKeys = Object.keys(licenses);

  return (
    <div>
      <SectionHeader
        eyebrow="06 · Data & Model Cards"
        title="What this system is, what it is not, and how it was measured."
        lead="Cards are generated from saved audit and evaluation artifacts. The snapshot is historical and public; labels are company-reported response categories, not findings of merit or wrongdoing. Demo probabilities are precomputed and the demo sample is not prevalence-representative."
      />

      <div className="metric-grid">
        <Metric label="Snapshot rows" value={int(verified.rows ?? snapshot.rows)} note={`${int(verified.narrative_rows)} with narrative · ${asStr(verified.date_min)} to ${asStr(verified.date_max)}`} />
        <Metric label="Binary labeled rows" value={int(asObj(asObj(auditObj.label_audit).binary_cohort).rows)} note={`Prevalence ${pct(asObj(asObj(auditObj.label_audit).binary_cohort).prevalence, 1)} relief (monetary + non-monetary)`} />
        <Metric label="Exact duplicate excess" value={int(verified.exact_duplicate_excess)} note={`${pct(dup.duplicate_excess_share, 1)} of narrative rows · normalized excess ${int(verified.normalized_duplicate_excess)}`} tone="warn" />
        <Metric label="Primary test rows" value={int(asObj(asObj(splitCounts.test).rows))} note={`${int(asObj(splitCounts.test).narrative_rows)} narratives · zero group overlap across splits`} />
        <Metric label="PR-AUC on primary test" value={dec(primaryTest.pr_auc, 4)} note={`Threshold ${dec(cal.selected_threshold, 2)} · calibrator ${labelize(asStr(cal.selected, '—'))}`} tone="accent" />
        <Metric label="Published gates" value={`${gates.filter((g) => g.status === 'PASS').length} PASS / ${gates.filter((g) => g.status === 'PARTIAL').length} PARTIAL / ${gates.filter((g) => g.status === 'FAIL').length} FAIL`} note="Honest ledger; see Metrics tab for failures and shortfalls" />
      </div>

      <div className="two-col cards-layout">
        <Panel title="Data card · pinned CFPB snapshot" subtitle="Public Consumer Financial Protection Bureau complaint export, Nov–Dec 2025. No live monitoring.">
          <KeyValue
            rows={[
              ['File', <code key="file">{asStr(verified.cpbf_file ?? snapshot.file, 'CCDB_Export_14_November_2025_through_December_2025.zip')}</code>],
              ['Vintage / dates', `${asStr(snapshot.date_min)} → ${asStr(snapshot.date_max)} · rows ${int(snapshot.rows)} · fields ${int(snapshot.fields)}`],
              ['SHA-256', <code key="sha" className="hash">{asStr(snapshot.sha256)}</code>],
              ['Narrative rows', `${int(verified.narrative_rows)} (${pct(asNum(verified.narrative_rows) / asNum(verified.rows), 1)} of rows) · binary-labeled ${int(verified.narrative_binary_rows)}`],
              ['Label proxy', 'Company response: Closed with monetary or non-monetary relief vs Closed with explanation. Untimely (2,581) and In progress (1) excluded from binary label and disclosed.'],
              ['Companies / states / products', `${int(verified.companies)} distinct companies · ${int(verified.states)} states/territories · ${int(verified.products)} products`],
              ['Channels', channel.map((c) => `${asStr(c.channel)} ${pct(c.narrative_coverage, 1)} narrative coverage`).join(' · ')],
              ['Months', month.map((m) => `${asStr(m.month)} ${int(m.rows)} rows / ${int(m.narrative_rows)} narratives`).join(' · ')],
              ['Tags reconciliation', asStr(asObj(selection.tags_reconciliation).explanation, '21,795 rows with at least one tag; inclusive tag counts 16,697 Servicemember / 6,365 Older American.')],
              ['Redaction', `${int(redaction.narratives_with_xxxx)} narratives contain XXXX (${pct(redaction.share_with_xxxx, 1)}); export scrub counts: ${Object.entries(pii).map(([k, v]) => `${k}=${int(v)}`).join(', ')}`],
              ['Concentration', `${int(concentration.company_count)} companies · top-3 share of rows ${pct(concentration.top3_share_of_rows, 1)} · top-3 share of narratives ${pct(concentration.top3_share_of_narratives, 1)}`],
              ['Duplicate structure', `Exact: ${int(dup.distinct_narratives)} distinct / ${int(dup.duplicate_excess)} excess / max repeat ${int(dup.max_repeat)}. Normalized: ${int(dupNorm.distinct_narratives)} distinct / ${int(dupNorm.duplicate_excess)} excess.`],
              ['Split policy', 'Chronological first-seen group-disjoint split (normalized narrative hash + template group). Train / validation / test groups never overlap. December secondary temporal-all cohort reported separately, not used for selection.'],
            ]}
          />
          <div className="callout callout-warn">
            <strong>Selection bias (non-random narrative availability).</strong> All 134,641 narratives come from Web submissions;
            narrative coverage spans {pct(Math.min(...asArr(selection.by_product).map((r) => asNum(asObj(r).narrative_coverage))), 1)} to{' '}
            {pct(Math.max(...asArr(selection.by_product).map((r) => asNum(asObj(r).narrative_coverage))), 1)} across products. Narrative
            models apply only to the narrative-bearing cohort; do not generalize their metrics to all complaints or to non-Web channels.
            Residual PII risk remains after redaction; source data is not redistributed and demo excerpts are truncated to 700 characters
            and PII-scrubbed.
          </div>
          <div className="table-wrap">
            <table className="data-table compact">
              <thead>
                <tr>
                  <th scope="col">Product</th>
                  <th scope="col">Rows</th>
                  <th scope="col">Share</th>
                  <th scope="col">Narrative coverage</th>
                  <th scope="col">Relief rate (binary)</th>
                </tr>
              </thead>
              <tbody>
                {asArr(selection.by_product).map((raw) => {
                  const p = asObj(raw);
                  return (
                    <tr key={asStr(p.product)}>
                      <td>{productShort(asStr(p.product))}</td>
                      <td className="num">{int(p.rows)}</td>
                      <td className="num">{pct(p.share, 1)}</td>
                      <td className="num">{pct(p.narrative_coverage, 1)}</td>
                      <td className="num">{pct(p.relief_rate_binary, 1)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Panel>

        <div>
          <Panel title="Model card · structured triage score" subtitle="Decision support for prioritization, not a decision system.">
            <KeyValue
              rows={[
                ['Primary model', `${primaryName.replace(/_/g, ' ')} · gradient-boosted trees`],
                ['Features', 'Intake-only structured fields: product, sub-product, issue, sub-issue, company identity (company-aware variant), channel, state, tags, date parts, narrative presence, redacted length. No post-outcome fields: response, timeliness, date sent, complaint ID.'],
                ['Label', 'Historical company-reported response proxy: monetary/non-monetary relief vs explanation-only; excluded untimely/in-progress.'],
                ['Evaluation protocol', 'Validation-only calibration/threshold/selection; test scored once; 1,000-resample group bootstrap, seed 20251231; Holm correction across four primary hypotheses; slice CIs suppressed when n < 30.'],
                ['Validation-selected threshold', `${dec(cal.selected_threshold, 2)} · calibrator ${labelize(asStr(cal.selected, '—'))}`],
                ['Test metrics', `PR-AUC ${dec(primaryTest.pr_auc, 4)} · ROC-AUC ${dec(primaryTest.roc_auc, 3)} · recall@top10% ${pct(primaryTest.recall_at_top10, 1)} · precision@top10% ${pct(primaryTest.precision_at_top10, 1)} · Brier skill ${dec(asObj(cal.test_calibrated).brier_skill, 3)} · ECE ${dec(asObj(cal.test_calibrated).ece_equal_width, 4)}`],
                ['Narrative models', 'TF-IDF + logistic (word n-grams; char_wb omitted) is a strong baseline. MiniLM embeddings + logistic fallback scores below it on test PR-AUC (G4a negative). Narrative GBDT companion is reported separately; narrative models apply only to narrative-bearing rows.'],
                ['DistilBERT status', 'Requested encoder fine-tune was not run within CPU timebox; registered fallback (MiniLM + logistic head) used and disclosed. No claim of a fine-tuned DistilBERT checkpoint.'],
                ['LLM extraction status', `Qwen2.5-1.5B-Instruct GGUF Q4_K_M local CPU extraction on a gold sample n=${int(goldG6.gold_set_size)}; experimental, not used in triage (G4b not evaluated). Reference labels are rule-assisted single-annotator.`],
              ]}
            />
            <p className="fine-print">
              Risk bands (low &lt;0.33, medium [0.33,0.66), high ≥0.66) are triage display bands. Company-aware variants use company
              identity; outputs are never a ranking of companies. See the Metrics tab and gate ledger for all measured shortfalls.
            </p>
          </Panel>

          <Panel title="Gate ledger summary" subtitle="Full requirement text, measured JSON, and evidence paths appear in the Metrics tab.">
            {gates.length === 0 ? (
              <p className="muted">Gate ledger not generated yet.</p>
            ) : (
              <ul className="gate-summary-list">
                {gates.map((g) => (
                  <li key={g.id}>
                    <strong>{g.id}</strong> <StatusBadge status={g.status} />
                    <span className="gate-req">{g.requirement || 'Requirement recorded in config/default.yaml'}</span>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>
      </div>

      <Panel title="Split audit" subtitle="Primary evaluation is chronological and group-disjoint; the December temporal-all cohort is a disclosed secondary stress test, not used for selection." data-testid="split-table">
        <div className="two-col">
          <div className="table-wrap">
            <table className="data-table compact">
              <thead>
                <tr>
                  <th scope="col">Primary split</th>
                  <th scope="col">Rows</th>
                  <th scope="col">Binary labeled</th>
                  <th scope="col">Groups</th>
                  <th scope="col">Narrative rows</th>
                </tr>
              </thead>
              <tbody>
                {(['train', 'validation', 'test'] as const).map((name) => {
                  const s = asObj(splitCounts[name]);
                  return (
                    <tr key={name}>
                      <td>{labelize(name)}</td>
                      <td className="num">{int(s.rows)}</td>
                      <td className="num">{int(s.binary_labeled_rows)}</td>
                      <td className="num">{int(s.groups)}</td>
                      <td className="num">{int(s.narrative_rows)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <div>
            <KeyValue
              rows={[
                ['Group overlap checks', Object.entries(asObj(splitAudit.group_overlap_checks)).map(([k, v]) => `${k.replace(/_/g, '–')}=${String(v)}`).join(' · ')],
                ['Raw date buckets', Object.entries(asObj(splitAudit.raw_date_buckets)).map(([k, v]) => `${k}=${int(v)}`).join(' · ')],
                ['December temporal-all', `${int(temporal.dec_rows)} rows · ${int(temporal.dec_narrative_rows)} narratives (${int(temporal.dec_narrative_rows_from_earlier_seen_groups)} from earlier seen groups) · strict primary test December rows ${int(temporal.dec_rows_assigned_primary_test)}`],
                ['Secondary use', 'Reported only as a retrospective stability check. Primary selection and gates use only the group-disjoint validation/test protocol.'],
              ]}
            />
          </div>
        </div>
      </Panel>

      <div className="two-col">
        <Panel title="Licenses, attribution & artifacts" subtitle="Offline CPU stack: no paid APIs, no cloud calls, no external network at runtime.">
          <div className="table-wrap">
            <table className="data-table compact">
              <thead>
                <tr>
                  <th scope="col">Component</th>
                  <th scope="col">Name</th>
                  <th scope="col">License / note</th>
                </tr>
              </thead>
              <tbody>
                {MODEL_ROWS.map((r) => (
                  <tr key={r.role}>
                    <td>{r.role}</td>
                    <td>
                      <strong>{r.name}</strong>
                      <div className="subline">{r.detail}</div>
                    </td>
                    <td>{r.license}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {goldModel.gguf_sha256 ? (
            <p className="fine-print">
              Extraction GGUF SHA-256 <code className="hash">{asStr(goldModel.gguf_sha256)}</code> · repository{' '}
              <code>{asStr(goldModel.gguf_repo)}</code> rev <code>{asStr(goldModel.gguf_revision)}</code>.
            </p>
          ) : null}
          <div className="license-summary">
            <p className="fine-print">
              License ledger: {licenseKeys.length ? licenseKeys.join(', ') : 'licenses/ledger.json (see repository NOTICE.md)'}.
              {Object.keys(ledgerSummary).length
                ? ` Summary: ${Object.entries(ledgerSummary)
                    .slice(0, 8)
                    .map(([k, v]) => `${k.replace(/_/g, ' ')} ${typeof v === 'number' || typeof v === 'string' ? String(v) : JSON.stringify(v)}`)
                    .join(' · ')}`
                : ''}
              {Object.keys(ledgerEcosystems).length ? ` Ecosystems: ${Object.keys(ledgerEcosystems).join(', ')}.` : ''}
            </p>
            <p className="fine-print">
              Source attribution: {aggregate.attribution} Full attribution in the repository's <code>NOTICE.md</code> and the served{' '}
              <a href="./attribution.txt">attribution.txt</a>. This project does not claim CFPB endorsement; CFPB data has no SPDX
              license identifier — public FOIA data is redistributed only in derived/redacted, non-raw form with attribution and
              caveats.
            </p>
          </div>
        </Panel>

        <div>
          <Panel title="Known limitations" subtitle="Read before using any score or excerpt.">
            <ul className="limitations-list">
              {aggregate.limitations.map((l) => (
                <li key={l}>{l}</li>
              ))}
            </ul>
          </Panel>
          <Panel title="Non-claims" subtitle="What this project explicitly does not assert.">
            <ul className="limitations-list non-claims-list">
              {aggregate.non_claims.map((c) => (
                <li key={c}>{c}</li>
              ))}
              <li>No finding or inference of company wrongdoing, unlawful discrimination, complaint merit, or future company behavior.</li>
              <li>No live monitoring, consumer advice, legal advice, credit advice, or automated adverse decisions; every AI component is assistive/experimental.</li>
            </ul>
            <p className="fine-print">
              Disclaimer shown persistently in the workbench: {aggregate.disclaimer}
            </p>
          </Panel>
        </div>
      </div>

      <Panel title="Reproduce & verify (offline CPU)" subtitle="Repository commands; raw snapshot and large model binaries stay in ignored caches, never committed.">
        <pre className="command-block">{`# Setup (Python 3.11 + Node 22+), raw snapshot held outside git
uv sync
COMPLAINTOPS_DATA_DIR=<cache-dir> uv run python scripts/audit_dataset.py
COMPLAINTOPS_DATA_DIR=<cache-dir> uv run python scripts/split_dataset.py
COMPLAINTOPS_DATA_DIR=<cache-dir> uv run python scripts/train_ml.py
COMPLAINTOPS_DATA_DIR=<cache-dir> uv run python scripts/build_embeddings.py
COMPLAINTOPS_DATA_DIR=<cache-dir> uv run python scripts/train_ai.py
COMPLAINTOPS_DATA_DIR=<cache-dir> uv run python scripts/duplicate_clusters.py
COMPLAINTOPS_DATA_DIR=<cache-dir> uv run python scripts/run_llm_extraction.py --n 150 --threads 8
COMPLAINTOPS_DATA_DIR=<cache-dir> uv run python scripts/evaluate.py
COMPLAINTOPS_DATA_DIR=<cache-dir> uv run python scripts/export_demo_data.py
uv run pytest -q
cd web && npm ci && npm run lint && npm run typecheck && npm run build && npx playwright test
docker compose up --build`}</pre>
        <p className="fine-print">
          Exact measured runtimes, exit codes, image sizes, gate statuses, and deviations are recorded in{' '}
          <code>docs/build-report.md</code> and <code>docs/acceptance.md</code>. This workbench reads bundled JSON only; no live
          complaint data or external requests.
        </p>
      </Panel>
    </div>
  );
}
