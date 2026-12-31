import { useCallback, useEffect, useState } from 'react';
import type { ViewId } from './types';
import { asStr } from './lib/format';
import { useLabData } from './lib/data';
import { TriageView } from './views/TriageView';
import { EvidenceView } from './views/EvidenceView';
import { DuplicatesView } from './views/DuplicatesView';
import { MetricsView } from './views/MetricsView';
import { ErrorsView } from './views/ErrorsView';
import { CardsView } from './views/CardsView';

const NAV: { id: ViewId; label: string; short: string }[] = [
  { id: 'triage', label: 'Triage Workbench', short: 'Triage' },
  { id: 'evidence', label: 'Evidence Card', short: 'Evidence' },
  { id: 'duplicates', label: 'Duplicate Inspector', short: 'Duplicates' },
  { id: 'metrics', label: 'Metrics & Calibration', short: 'Metrics' },
  { id: 'errors', label: 'Error Gallery', short: 'Errors' },
  { id: 'cards', label: 'Data & Model Cards', short: 'Cards' },
];

function viewFromHash(): ViewId {
  const h = window.location.hash.replace(/^#\/?/, '').toLowerCase();
  const match = NAV.find((n) => n.id === h);
  return match ? match.id : 'triage';
}

export function App() {
  const [view, setView] = useState<ViewId>(viewFromHash);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const { demo, aggregate, loading, error, retry } = useLabData();

  useEffect(() => {
    const onHash = () => setView(viewFromHash());
    window.addEventListener('hashchange', onHash);
    if (!window.location.hash) window.history.replaceState(null, '', '#triage');
    return () => window.removeEventListener('hashchange', onHash);
  }, []);

  const navigate = useCallback((next: ViewId) => {
    if (window.location.hash !== `#${next}`) window.location.hash = next;
    setView(next);
  }, []);

  const openCaseInTriage = useCallback(
    (id: string) => {
      setSelectedId(id);
      navigate('triage');
    },
    [navigate],
  );

  const openEvidence = useCallback(
    (id: string) => {
      setSelectedId(id);
      navigate('evidence');
    },
    [navigate],
  );

  const disclaimer =
    asStr(aggregate?.disclaimer, '') ||
    asStr(demo?.disclaimer, '') ||
    'Historical public CFPB snapshot (Nov–Dec 2025). Decision support for human reviewers only; no company wrongdoing, merit, legal, or ranking claims; no automated adverse decisions.';

  const vintageLabel = aggregate?.data_vintage?.label ?? demo?.data_vintage?.label ?? 'CFPB Nov–Dec 2025 snapshot';
  const snapshotSha = aggregate?.data_vintage?.snapshot_sha256 ?? demo?.data_vintage?.snapshot_sha256 ?? '';

  return (
    <div className="app-shell">
      <a
        className="skip-link"
        href="#main-content"
        onClick={(e) => {
          e.preventDefault();
          const main = document.getElementById('main-content');
          main?.focus();
          main?.scrollIntoView({ block: 'start' });
        }}
      >
        Skip to main content
      </a>
      <div className="vintage-banner" role="note" data-testid="vintage-banner">
        <div className="vintage-inner">
          <span className="vintage-tag">Historical benchmark · offline demo</span>
          <span className="vintage-text">
            {vintageLabel} · redacted precomputed excerpts · decision support only — no live monitoring, no company ranking, no automated adverse decisions.
          </span>
        </div>
      </div>
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <span className="brand-mark" aria-hidden="true">
              CO
            </span>
            <div>
              <h1 className="brand-name">
                ComplaintOps <span>Lab</span>
              </h1>
              <p className="brand-sub">Consumer complaint triage · audit ledger workbench</p>
            </div>
          </div>
          <div className="topbar-meta">
            <span className="meta-chip">Model v1.0 · validation-selected threshold 0.34</span>
            <span className="meta-chip">Offline CPU · no external calls</span>
          </div>
        </div>
        <nav className="main-nav" aria-label="Workbench views">
          <div className="nav-inner">
            {NAV.map((item, idx) => (
              <a
                key={item.id}
                href={`#${item.id}`}
                className={`nav-link ${view === item.id ? 'active' : ''}`}
                aria-current={view === item.id ? 'page' : undefined}
                onClick={() => setView(item.id)}
                data-testid={`nav-${item.id}`}
              >
                <span className="nav-num">0{idx + 1}</span>
                <span className="nav-label-full">{item.label}</span>
                <span className="nav-label-short">{item.short}</span>
              </a>
            ))}
          </div>
        </nav>
      </header>

      <main id="main-content" className="main-content" tabIndex={-1}>
        {loading ? (
          <div className="state-panel" role="status" aria-live="polite" data-testid="loading-state">
            <div className="spinner" aria-hidden="true" />
            <div>
              <h2>Loading the offline workbench…</h2>
              <p>Reading bundled redacted demo cases and saved evaluation artifacts. No network requests leave this page.</p>
            </div>
          </div>
        ) : error || !demo || !aggregate ? (
          <div className="state-panel state-error" role="alert" data-testid="error-state">
            <div>
              <h2>The workbench data could not be loaded</h2>
              <p>
                {error ?? 'The demo bundle is missing or malformed.'} Check that <code>data/cases.json</code> and{' '}
                <code>data/aggregate.json</code> are served next to this page, then retry.
              </p>
              <button type="button" className="btn btn-primary" onClick={retry}>
                Retry loading data
              </button>
            </div>
          </div>
        ) : (
          <>
            {view === 'triage' ? (
              <TriageView
                cases={demo.cases}
                aggregate={aggregate}
                selectedId={selectedId}
                onSelect={setSelectedId}
                onOpenEvidence={openEvidence}
                onOpenDuplicates={() => navigate('duplicates')}
              />
            ) : null}
            {view === 'evidence' ? (
              <EvidenceView
                cases={demo.cases}
                aggregate={aggregate}
                selectedId={selectedId}
                onSelect={setSelectedId}
                onGoTriage={() => navigate('triage')}
              />
            ) : null}
            {view === 'duplicates' ? (
              <DuplicatesView cases={demo.cases} aggregate={aggregate} onOpenCase={openCaseInTriage} />
            ) : null}
            {view === 'metrics' ? <MetricsView aggregate={aggregate} /> : null}
            {view === 'errors' ? (
              <ErrorsView
                cases={demo.cases}
                aggregate={aggregate}
                onOpenCase={openCaseInTriage}
                onOpenEvidence={openEvidence}
              />
            ) : null}
            {view === 'cards' ? <CardsView aggregate={aggregate} /> : null}
          </>
        )}
      </main>

      <footer className="site-footer">
        <div className="footer-inner">
          <div className="footer-disclaimer" data-testid="footer-disclaimer">
            <strong>Disclaimer.</strong> {disclaimer}
          </div>
          <div className="footer-meta">
            <span>
              Data vintage: {vintageLabel}
              {snapshotSha ? (
                <>
                  {' '}
                  · snapshot SHA-256 <code className="hash">{snapshotSha.slice(0, 16)}…</code>
                </>
              ) : null}
            </span>
            <span>
              Attribution: U.S. Consumer Financial Protection Bureau public complaint data; no CFPB endorsement implied. See{' '}
              <a href="./attribution.txt">attribution.txt</a>.
            </span>
            <span>
              Redacted demo excerpts only · no raw complaint data or model weights redistributed · models and metrics reproducible
              from ignored caches; see repository NOTICE.md and docs/.
            </span>
          </div>
        </div>
      </footer>
    </div>
  );
}

export default App;
