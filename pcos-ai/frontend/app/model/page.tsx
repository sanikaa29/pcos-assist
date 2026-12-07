"use client";

import { useEffect, useState } from "react";
import { API } from "@/lib/api";
import { Shell } from "@/components/Shell";
import { dom, pct } from "@/lib/domains";

type TierCard = {
  label: string; n_features: number; threshold: number; cv_auc: number;
  test: Record<string, number>; domain_importance: { domain: string; importance: number }[];
  top_features: { feature: string; importance: number }[]; phenotypes: Record<string, number>;
};
type Card = {
  built_at: string; model: string; threshold_policy: string; kb_passages: number;
  dataset: { rows: number; prevalence: number; train: number; test: number; source: string };
  cleaning_log: string[]; tiers: Record<string, TierCard>;
  full_ci: { low: Record<string, number>; high: Record<string, number> };
  subgroups: { group: string; n: number; prevalence: number; recall: number | null; precision: number; false_pos_rate: number }[];
  retrieval: Record<string, Record<string, number>>;
};

const ORDER = ["clinical", "clinical_lab", "clinical_usg", "full"];

export default function ModelCard() {
  const [c, setC] = useState<Card | null>(null);
  const [err, setErr] = useState(false);
  useEffect(() => { fetch(`${API}/api/model-card`).then((r) => r.json()).then(setC).catch(() => setErr(true)); }, []);

  return (
    <Shell active="model">
      {err && <p className="pt-16 text-androgen">The model service is not running on port 8000.</p>}
      {!c && !err && <p className="pt-16 text-ink-2">Loading…</p>}
      {c && (
        <div className="pt-10">
          <h1 className="display text-[clamp(34px,5vw,56px)]">Model card</h1>
          <p className="mt-4 max-w-[68ch] text-[15.5px] leading-relaxed text-ink-2">
            {c.model}. {c.threshold_policy}. {c.dataset.source}: {c.dataset.rows} women, {pct(c.dataset.prevalence, 1)} with PCOS, split
            {" "}{c.dataset.train} / {c.dataset.test} (stratified). Every number below is on the {c.dataset.test} held-out patients.
          </p>

          <section className="mt-12 border-t-2 border-ink pt-4">
            <h2 className="caps text-[12px]">Four models, one per set of available tests</h2>
            <div className="mt-5 overflow-x-auto">
              <table className="w-full min-w-[720px] text-[14px] tabular-nums">
                <thead>
                  <tr className="border-b border-ink text-left text-[12px] text-ink-2">
                    {["Model", "Inputs", "Threshold", "AUC", "Recall", "Precision", "Specificity", "TP · FN · FP · TN"].map((h) => (
                      <th key={h} scope="col" className="py-2 pr-4 font-medium">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {ORDER.map((k) => {
                    const t = c.tiers[k];
                    return (
                      <tr key={k} className="border-b border-hair-2">
                        <th scope="row" className="py-2.5 pr-4 text-left font-semibold">{t.label}</th>
                        <td className="py-2.5 pr-4">{t.n_features}</td>
                        <td className="py-2.5 pr-4">{t.threshold.toFixed(3)}</td>
                        <td className="py-2.5 pr-4">
                          <span className="inline-flex items-center gap-2">
                            <span className="h-2 w-20 bg-hair-2"><span className="block h-full bg-ovarian" style={{ width: `${((t.test.roc_auc - 0.5) / 0.5) * 100}%` }} /></span>
                            {t.test.roc_auc.toFixed(3)}
                          </span>
                        </td>
                        <td className="py-2.5 pr-4">{pct(t.test.recall, 1)}</td>
                        <td className="py-2.5 pr-4">{pct(t.test.precision, 1)}</td>
                        <td className="py-2.5 pr-4">{pct(t.test.specificity, 1)}</td>
                        <td className="py-2.5 pr-4 text-ink-2">{t.test.tp} · {t.test.fn} · {t.test.fp} · {t.test.tn}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <p className="mt-3 max-w-[72ch] text-[13px] text-ink-2">
              Full model 95% bootstrap intervals: AUC {c.full_ci.low.roc_auc.toFixed(3)}–{c.full_ci.high.roc_auc.toFixed(3)}, recall {pct(c.full_ci.low.recall)}–{pct(c.full_ci.high.recall)},
              precision {pct(c.full_ci.low.precision)}–{pct(c.full_ci.high.precision)}. Ultrasound follicle counts are part of the PCOS definition, so the
              ultrasound tiers partly re-learn the label; the clinical-only tier is the fairer estimate of screening value.
            </p>
          </section>

          <div className="mt-14 grid gap-x-12 gap-y-14 lg:grid-cols-2">
            <section className="border-t-2 border-ink pt-4">
              <h2 className="caps text-[12px]">What the full model leans on</h2>
              <ul className="mt-5 grid gap-2.5">
                {c.tiers.full.domain_importance.map((d) => {
                  const max = c.tiers.full.domain_importance[0].importance;
                  return (
                    <li key={d.domain} className="grid grid-cols-[minmax(0,15rem)_1fr] items-center gap-4 text-[13.5px]">
                      <span>{d.domain}</span>
                      <span className="h-4" style={{ width: `${(d.importance / max) * 100}%`, background: dom(d.domain).color }} />
                    </li>
                  );
                })}
              </ul>
              <p className="mt-4 text-[12.5px] text-ink-3">Mean absolute SHAP per domain on training patients.</p>
            </section>

            <section className="border-t-2 border-ink pt-4">
              <h2 className="caps text-[12px]">Where it errs: subgroups (full model, test set)</h2>
              <table className="mt-5 w-full text-[13.5px] tabular-nums">
                <thead>
                  <tr className="border-b border-ink text-left text-[12px] text-ink-2">
                    {["Group", "n", "Prevalence", "Recall", "False-positive rate"].map((h) => <th key={h} className="py-1.5 pr-3 font-medium">{h}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {c.subgroups.map((s) => (
                    <tr key={s.group} className={`border-b border-hair-2 ${s.false_pos_rate > 0.3 ? "font-semibold" : ""}`}>
                      <td className="py-1.5 pr-3">{s.group}</td>
                      <td className="py-1.5 pr-3">{s.n}</td>
                      <td className="py-1.5 pr-3">{pct(s.prevalence)}</td>
                      <td className="py-1.5 pr-3">{s.recall === null ? "—" : pct(s.recall)}</td>
                      <td className="py-1.5 pr-3">{pct(s.false_pos_rate)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="mt-3 text-[12.5px] text-ink-3">Small groups: read with care. Bold rows have a false-positive rate above 30%.</p>
            </section>

            <section className="border-t-2 border-ink pt-4">
              <h2 className="caps text-[12px]">Retrieval quality, {c.kb_passages} curated passages, 24 labelled queries</h2>
              <table className="mt-5 w-full text-[13.5px] tabular-nums">
                <thead>
                  <tr className="border-b border-ink text-left text-[12px] text-ink-2">
                    {["Retriever", "Hit@1", "Hit@3", "Hit@5", "MRR"].map((h) => <th key={h} className="py-1.5 pr-3 font-medium">{h}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {["sparse", "dense", "hybrid"].map((m) => (
                    <tr key={m} className="border-b border-hair-2">
                      <td className="py-1.5 pr-3 capitalize">{m === "dense" ? "Dense (TF-IDF + SVD)" : m === "sparse" ? "Sparse (TF-IDF)" : "Hybrid (RRF)"}</td>
                      {["hit@1", "hit@3", "hit@5", "MRR"].map((k) => <td key={k} className="py-1.5 pr-3">{c.retrieval[m][k].toFixed(3)}</td>)}
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="mt-3 text-[12.5px] text-ink-3">Offline build: no PubMed fetch and no embedding download. The notebook&rsquo;s bge-small embedder scored MRR 0.958.</p>
            </section>

            <section className="border-t-2 border-ink pt-4">
              <h2 className="caps text-[12px]">Data cleaning applied</h2>
              <ul className="mt-5 grid gap-1.5 text-[13px] text-ink-2">
                {c.cleaning_log.map((l) => <li key={l} className="flex gap-2"><span className="mt-[0.5em] h-1.5 w-1.5 shrink-0 bg-ink" aria-hidden />{l}</li>)}
              </ul>
            </section>
          </div>
        </div>
      )}
    </Shell>
  );
}
