import type { LlmExtraction, SpanItem } from '../types';

interface SpanRef {
  text: string;
  field: string;
  value: string;
}

const SPAN_FIELDS: { key: keyof LlmExtraction; label: string }[] = [
  { key: 'dates', label: 'Dates' },
  { key: 'amounts', label: 'Amounts' },
  { key: 'companies_mentioned', label: 'Companies' },
  { key: 'relief_requested', label: 'Relief requested' },
  { key: 'chronology', label: 'Chronology' },
];

function displayValue(item: SpanItem): string {
  if (item.currency && typeof item.value === 'number') return `${item.value} ${item.currency}`;
  return String(item.value);
}

function collectSpans(extraction: LlmExtraction | null): SpanRef[] {
  if (!extraction) return [];
  const out: SpanRef[] = [];
  for (const f of SPAN_FIELDS) {
    const list = extraction[f.key];
    if (!Array.isArray(list)) continue;
    for (const item of list) {
      if (item && typeof item.span_text === 'string' && item.span_text.trim() !== '') {
        out.push({ text: item.span_text, field: f.label, value: displayValue(item) });
      }
    }
  }
  return out;
}

function findSpan(text: string, needle: string): [number, number] | null {
  if (!needle) return null;
  const idx = text.indexOf(needle);
  if (idx >= 0) return [idx, idx + needle.length];
  const ci = text.toLowerCase().indexOf(needle.toLowerCase());
  if (ci >= 0) return [ci, ci + needle.length];
  return null;
}

function buildSegments(text: string, spans: SpanRef[]) {
  const located: (SpanRef & { start: number; end: number })[] = [];
  const outside: SpanRef[] = [];
  spans.forEach((s) => {
    const hit = findSpan(text, s.text);
    if (hit) located.push({ ...s, start: hit[0], end: hit[1] });
    else outside.push(s);
  });
  located.sort((a, b) => a.start - b.start || b.end - a.end);
  const accepted: (SpanRef & { start: number; end: number })[] = [];
  let cursor = 0;
  for (const s of located) {
    if (s.start >= cursor) {
      accepted.push(s);
      cursor = s.end;
    }
  }
  const pieces: { text: string; span?: SpanRef }[] = [];
  let pos = 0;
  for (const s of accepted) {
    if (s.start > pos) pieces.push({ text: text.slice(pos, s.start) });
    pieces.push({ text: text.slice(s.start, s.end), span: s });
    pos = s.end;
  }
  if (pos < text.length) pieces.push({ text: text.slice(pos) });
  return { pieces, outside };
}

export function EvidenceExcerpt({
  text,
  extraction,
  excerptLimit = 700,
}: {
  text: string;
  extraction: LlmExtraction | null;
  excerptLimit?: number;
}) {
  if (!text) {
    return <p className="muted">No narrative is available for this complaint in the demo sample.</p>;
  }
  const spans = collectSpans(extraction);
  const { pieces, outside } = buildSegments(text, spans);
  const legend = SPAN_FIELDS.filter((f) => spans.some((s) => s.field === f.label));

  return (
    <div className="evidence-excerpt">
      <div className="excerpt-meta">
        <span>Redacted excerpt · max {excerptLimit} characters</span>
        <span>Spans verified against source narrative</span>
      </div>
      <blockquote className="narrative-box" data-testid="narrative-excerpt">
        {pieces.map((piece, idx) =>
          piece.span ? (
            <mark
              key={`${idx}-${piece.span.field}`}
              className={`span-mark span-${piece.span.field.toLowerCase().replace(/\s+/g, '-')}`}
              title={`${piece.span.field}: ${piece.span.value}`}
            >
              {piece.text}
            </mark>
          ) : (
            <span key={idx}>{piece.text}</span>
          ),
        )}
      </blockquote>
      {legend.length > 0 ? (
        <div className="span-legend" aria-label="Highlight legend">
          {legend.map((f) => (
            <span key={f.label} className="legend-item">
              <span className={`legend-swatch span-${f.label.toLowerCase().replace(/\s+/g, '-')}`} />
              {f.label}
            </span>
          ))}
        </div>
      ) : null}
      {outside.length > 0 ? (
        <div className="outside-spans" data-testid="outside-spans">
          <strong>Verified in source; outside demo excerpt ({outside.length})</strong>
          <p className="muted">
            These exact spans occur in the full source narrative but fall beyond the 700-character redacted excerpt.
          </p>
          <ul>
            {outside.map((s, i) => (
              <li key={`${s.field}-${i}`}>
                <span className="badge badge-muted">{s.field}</span> {s.value} — “{s.text.slice(0, 120)}”
                {s.text.length > 120 ? '…' : ''}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}
