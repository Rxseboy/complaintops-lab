import type { JsonObject } from '../types';
import { asNum, asObj, asStr } from './format';

export interface GateEntry {
  id: string;
  status: string;
  requirement: string;
  checks: JsonObject;
  measured: JsonObject;
  evidence: string[];
  extra: JsonObject;
}

export function gateEntries(gatesRoot: unknown): GateEntry[] {
  const root = asObj(gatesRoot);
  const raw = asObj(root.gates);
  const entries = Object.keys(raw).length > 0 ? raw : root;
  return Object.entries(entries)
    .filter(([id, value]) => /^G\d+$/.test(id) && value !== null && typeof value === 'object')
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([id, value]) => {
      const o = asObj(value);
      return {
        id,
        status: asStr(o.status, 'OPEN'),
        requirement: asStr(o.requirement, ''),
        checks: asObj(o.checks),
        measured: asObj(o.measured),
        evidence: Array.isArray(o.evidence) ? o.evidence.map((x: unknown) => String(x)) : [],
        extra: o,
      };
    });
}

export function measuredSummary(measured: JsonObject, max = 4): string {
  const bits: string[] = [];
  for (const [key, value] of Object.entries(measured)) {
    if (bits.length >= max) break;
    if (typeof value === 'number') {
      bits.push(`${key.replace(/_/g, ' ')} ${Number.isInteger(value) ? value : value.toFixed(4)}`);
    } else if (typeof value === 'string' || typeof value === 'boolean') {
      bits.push(`${key.replace(/_/g, ' ')} ${String(value)}`);
    } else if (Array.isArray(value) && value.length === 0) {
      bits.push(`${key.replace(/_/g, ' ')} none`);
    }
  }
  return bits.join(' · ') || 'see details';
}

export function checkPassRatio(checks: JsonObject): { passed: number; total: number } {
  const values = Object.values(checks);
  return { passed: values.filter((v) => Boolean(v)).length, total: values.length };
}

export function firstNumber(source: unknown, path: string[], fallback = NaN): number {
  let cur: unknown = source;
  for (const p of path) {
    cur = asObj(cur)[p];
  }
  return asNum(cur, fallback);
}
