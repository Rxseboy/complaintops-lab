import { useCallback, useEffect, useState } from 'react';
import type { AggregateData, DemoData } from '../types';

export interface LoadedData {
  demo: DemoData | null;
  aggregate: AggregateData | null;
  loading: boolean;
  error: string | null;
  retry: () => void;
}

async function fetchJson<T>(name: string): Promise<T> {
  const base = import.meta.env.BASE_URL || './';
  const url = `${base}data/${name}`;
  const res = await fetch(url, { cache: 'no-store' });
  if (!res.ok) throw new Error(`Could not load ${name} (HTTP ${res.status})`);
  return (await res.json()) as T;
}

export function useLabData(): LoadedData {
  const [demo, setDemo] = useState<DemoData | null>(null);
  const [aggregate, setAggregate] = useState<AggregateData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    Promise.all([fetchJson<DemoData>('cases.json'), fetchJson<AggregateData>('aggregate.json')])
      .then(([cases, agg]) => {
        if (!active) return;
        setDemo(cases);
        setAggregate(agg);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Could not load the offline demo data.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [attempt]);

  const retry = useCallback(() => {
    setLoading(true);
    setError(null);
    setAttempt((n) => n + 1);
  }, []);
  return { demo, aggregate, loading, error, retry };
}
