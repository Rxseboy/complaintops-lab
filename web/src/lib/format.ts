import type { JsonObject } from '../types';

export function asObj(v: unknown): JsonObject {
  return v !== null && typeof v === 'object' && !Array.isArray(v) ? (v as JsonObject) : {};
}

export function asArr(v: unknown): unknown[] {
  return Array.isArray(v) ? v : [];
}

export function asNum(v: unknown, fallback = NaN): number {
  if (typeof v === 'number' && Number.isFinite(v)) return v;
  if (typeof v === 'string' && v.trim() !== '' && Number.isFinite(Number(v))) return Number(v);
  return fallback;
}

export function asStr(v: unknown, fallback = '—'): string {
  if (typeof v === 'string' && v.length > 0) return v;
  if (typeof v === 'number') return String(v);
  return fallback;
}

export function pct(v: unknown, digits = 1): string {
  const n = asNum(v);
  return Number.isFinite(n) ? `${(n * 100).toFixed(digits)}%` : '—';
}

export function dec(v: unknown, digits = 3): string {
  const n = asNum(v);
  return Number.isFinite(n) ? n.toFixed(digits) : '—';
}

export function int(v: unknown): string {
  const n = asNum(v);
  return Number.isFinite(n) ? Math.round(n).toLocaleString('en-US') : '—';
}

export function ciText(low: unknown, high: unknown, digits = 3): string {
  const a = asNum(low);
  const b = asNum(high);
  return Number.isFinite(a) && Number.isFinite(b) ? `[${a.toFixed(digits)}, ${b.toFixed(digits)}]` : '—';
}

export function signed(v: unknown, digits = 3): string {
  const n = asNum(v);
  if (!Number.isFinite(n)) return '—';
  return `${n >= 0 ? '+' : ''}${n.toFixed(digits)}`;
}

export function labelize(v: string): string {
  return v.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}

export function riskLabel(v: string): string {
  if (v === 'high') return 'High';
  if (v === 'medium') return 'Medium';
  if (v === 'low') return 'Low';
  return v;
}

export function productShort(v: string): string {
  return v.replace('Credit reporting or other personal consumer reports', 'Credit reporting');
}

export function statusClass(status: string): string {
  const s = status.toUpperCase();
  if (s === 'PASS') return 'status-pass';
  if (s === 'PARTIAL') return 'status-partial';
  if (s === 'FAIL') return 'status-fail';
  return 'status-open';
}
