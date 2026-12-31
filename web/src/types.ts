export type RiskBand = 'low' | 'medium' | 'high';

export interface SpanItem {
  value: string | number;
  span_text: string;
  currency?: string;
}

export interface LlmExtraction {
  alleged_issue_summary: string;
  alleged_issue_category: string;
  dates: SpanItem[];
  amounts: SpanItem[];
  companies_mentioned: SpanItem[];
  relief_requested: SpanItem[];
  chronology: SpanItem[];
}

export interface LlmEvidence {
  model: string;
  experimental: boolean;
  schema_valid: boolean;
  grounding?: { fields_total: number; grounded: number; ungrounded: number };
  extraction: LlmExtraction | null;
  unsupported_fields: { field?: string; reason?: string; value?: unknown }[];
  note?: string;
}

export interface CalibrationBin {
  index: number;
  lower: number;
  upper: number;
  mean_predicted?: number | null;
  empirical_rate: number | null;
  n?: number;
}

export interface DemoCase {
  case_id: string;
  month: string;
  day_of_month: number;
  product: string;
  sub_product: string | null;
  issue: string;
  sub_issue: string | null;
  company_group: string;
  state: string | null;
  channel: string;
  tags: string[];
  narrative_available: boolean;
  narrative_excerpt: string;
  excerpt_redaction: { max_chars: number; pii_patterns_scrubbed: string[]; XXXX_preserved: boolean };
  relief_probability: number;
  risk_band: RiskBand;
  calibration_bin: CalibrationBin | null;
  confidence: string;
  abstain_reasons: string[];
  threshold: number;
  narrative_probability: number | null;
  historical_relief: number;
  error_type: 'false_positive' | 'false_negative' | null;
  exact_dup: boolean;
  near_dup_cluster_id: string | null;
  near_dup_cluster_size: number;
  llm_evidence: LlmEvidence | null;
  inclusion_reason: string;
  slice_attrs: Record<string, string>;
  model_version: string;
}

export interface DemoData {
  schema_version: string;
  generated_at: string;
  data_vintage: {
    label: string;
    snapshot_bytes: number;
    snapshot_sha256: string;
    rows: number;
    narrative_rows: number;
  };
  disclaimer: string;
  model_version: string;
  risk_band_rules: Record<string, string>;
  abstention_policy: Record<string, string>;
  sample_seed: number;
  n_cases: number;
  cases: DemoCase[];
}

export type JsonObject = Record<string, unknown>;

export interface AggregateData {
  schema_version: string;
  generated_at: string;
  title: string;
  data_vintage: DemoData['data_vintage'];
  disclaimer: string;
  demo_cases: number;
  demo_counts: {
    risk_band: Record<string, number>;
    product: Record<string, number>;
    narrative: number;
    llm_evidence: number;
    error_cases: number;
    duplicate_cases: number;
  };
  inclusion_note: string;
  audit: JsonObject;
  metrics: {
    ml?: JsonObject;
    ai?: JsonObject;
    calibration?: JsonObject;
    bootstrap?: JsonObject;
    ablations?: JsonObject;
    gold?: JsonObject;
    duplicates?: JsonObject;
  };
  gates: JsonObject;
  slices: Record<string, JsonObject[]>;
  curves: Record<string, JsonObject>;
  limitations: string[];
  non_claims: string[];
  licenses: JsonObject;
  attribution: string;
}

export type ViewId = 'triage' | 'evidence' | 'duplicates' | 'metrics' | 'errors' | 'cards';
