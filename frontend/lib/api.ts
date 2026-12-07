export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type View = "clinician" | "patient";

export type Field = {
  name: string;
  label: string;
  unit?: string;
  kind: "number" | "bool" | "choice";
  group: string;
  tier: "clinical" | "lab" | "usg";
  min?: number;
  max?: number;
  step?: number;
  hint?: string | null;
  required?: boolean;
  options?: { value: number; label: string }[];
};

export type TierPerf = { label: string; roc_auc: number; recall: number; precision: number; specificity: number };
export type Example = { label: string; patient_id: string; true_label: number; inputs: Record<string, number> };
export type Schema = { fields: Field[]; examples: Example[]; tiers: Record<string, TierPerf> };

export type Driver = { domain: string; short: string; plain: string; contribution: number; share: number };
export type TopFeature = { feature: string; key: string; value: string | number; domain: string; contribution: number; provided: boolean };
export type Flag = { domain: string; text: string; kind: "watch" | "exclude" | "urgent" };
export type Source = { id: string; tag: string; title: string; text: string; citation: string; url: string };
export type SimilarCase = {
  patient_id: string; similarity: number; pcos: number; age: number | null; bmi: number | null;
  cycle_irregular: number | null; foll_max: number | null; amh: number | null; lh_fsh: number | null;
};

export type Assessment = {
  id: string;
  tier: string;
  tier_label: string;
  tier_performance: { roc_auc: number; recall: number; precision: number; specificity: number; tp: number; fn: number; fp: number; tn: number };
  probability: number;
  threshold: number;
  band: "high" | "elevated" | "borderline" | "low";
  band_label: string;
  screen_positive: boolean;
  drivers: Driver[];
  key_drivers: Driver[];
  top_features: TopFeature[];
  flags: Flag[];
  rotterdam: { hyperandrogenism: boolean; ovulatory_dysfunction: boolean; pcom: boolean; pcom_assessed: boolean; criteria_met: number; phenotype: string | null };
  phenotype: string | null;
  similar_cases: SimilarCase[];
  similar_pcos: number;
  sources: Source[];
  derived: Record<string, number | null>;
  imputed: string[];
  n_tier_features: number;
  warnings: string[];
};

export async function getSchema(): Promise<Schema> {
  const r = await fetch(`${API}/api/schema`);
  if (!r.ok) throw new Error("schema");
  return r.json();
}

export async function assess(inputs: Record<string, number>): Promise<Assessment> {
  const r = await fetch(`${API}/api/assess`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ inputs }),
  });
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : "The assessment could not run.");
  }
  return r.json();
}

export type ReportEvent =
  | { type: "delta"; text: string }
  | { type: "replace"; text: string }
  | { type: "done"; generator: string; fallback_reason?: string };

export function streamReport(id: string, audience: View, onEvent: (e: ReportEvent) => void): () => void {
  const es = new EventSource(`${API}/api/report/${id}?audience=${audience}`);
  es.onmessage = (m) => {
    const ev = JSON.parse(m.data) as ReportEvent;
    onEvent(ev);
    if (ev.type === "done") es.close();
  };
  es.onerror = () => {
    es.close();
    onEvent({ type: "done", generator: "error" });
  };
  return () => es.close();
}
