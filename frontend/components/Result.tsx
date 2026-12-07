"use client";

import { useEffect, useMemo, useState } from "react";
import type { Assessment, View } from "@/lib/api";
import { BAND_STYLE, dom, pct } from "@/lib/domains";
import { Report } from "./Report";
import { Sparkle } from "./Shell";

const pts = (x: number) => `${x >= 0 ? "+" : "−"}${Math.abs(x * 100).toFixed(1)} pts`;

function useCountUp(target: number, ms = 900) {
  const [v, setV] = useState(target);
  useEffect(() => {
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let raf = 0;
    const t0 = performance.now();
    const tick = (t: number) => {
      const k = reduced ? 1 : Math.min(1, (t - t0) / ms);
      setV(target * (1 - Math.pow(2, -10 * k)));
      if (k < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, ms]);
  return v;
}

/* ---------------------------------------------------------------- signature: the dose bar */
function DoseBar({ a, view }: { a: Assessment; view: View }) {
  const segs = a.drivers.filter((d) => d.share > 0.005);
  const p = a.probability;
  return (
    <figure className="mt-8" aria-label={`Risk ${pct(p)} against a screening threshold of ${pct(a.threshold)}`}>
      <div className="relative">
        <div className="r-pill relative h-[72px] w-full overflow-hidden bg-sheet outline outline-1 -outline-offset-1 outline-hair sm:h-[88px]">
          <div className="grow absolute inset-y-0 left-0 flex" style={{ width: `${p * 100}%` }}>
            {segs.map((d) => {
              const D = dom(d.domain);
              const wide = d.share * p > 0.085;
              return (
                <div
                  key={d.domain}
                  className="relative flex h-full items-end overflow-hidden px-2 pb-2 [[data-view=patient]_&]:first:pl-6"
                  style={{ width: `${d.share * 100}%`, background: D.color, color: D.ink }}
                  title={`${d.domain}: ${pct(d.share)} of the risk-raising signal`}
                >
                  {wide && (
                    <span className={`truncate text-[12px] font-semibold leading-none ${d.share * p < 0.3 ? "hidden sm:inline" : ""}`}>
                      {view === "patient" ? D.short : D.short} <span className="font-normal opacity-80">{pct(d.share)}</span>
                    </span>
                  )}
                </div>
              );
            })}
          </div>
        </div>
        <div className="pointer-events-none absolute -top-3 -bottom-7 w-0 border-l-2 border-ink" style={{ left: `${a.threshold * 100}%` }}>
          <span className="absolute -bottom-0.5 left-1.5 whitespace-nowrap text-[11.5px] font-semibold">
            {view === "patient" ? "Screening cut-off" : `Threshold ${pct(a.threshold)}`}
          </span>
        </div>
      </div>
      <div className="relative mt-1 h-5 text-[11px] text-ink-3 tabular-nums" aria-hidden>
        {[0, 0.25, 0.5, 0.75, 1].map((t) => (
          <span key={t} className="absolute -translate-x-1/2 first:translate-x-0 last:-translate-x-full" style={{ left: `${t * 100}%` }}>{pct(t)}</span>
        ))}
      </div>
      <figcaption className="mt-5 flex flex-wrap gap-x-5 gap-y-2 text-[12.5px] text-ink-2">
        {segs.map((d) => (
          <span key={d.domain} className="flex items-center gap-1.5">
            <span className="r-pill h-3 w-3" style={{ background: dom(d.domain).color }} aria-hidden />
            {view === "patient" ? d.plain : d.domain}
            <span className="tabular-nums text-ink-3">{pct(d.share)}</span>
          </span>
        ))}
      </figcaption>
    </figure>
  );
}

function RiskStrip({ a, view }: { a: Assessment; view: View }) {
  const v = useCountUp(a.probability);
  const B = BAND_STYLE[a.band];
  const perf = a.tier_performance;
  const patient = view === "patient";
  return (
    <section className="pt-10" aria-labelledby="risk-h">
      <div className="grid items-end gap-x-10 gap-y-5 md:grid-cols-[auto_1fr]">
        <div>
          <h1 id="risk-h" className="sr-only">{patient ? "Your screening estimate" : "Estimated PCOS risk"}</h1>
          <p className="display relative text-[clamp(88px,14vw,168px)] tabular-nums" aria-live="polite">
            {patient && <Sparkle size={34} className="twinkle absolute -top-2 -right-6" />}
            {patient && <Sparkle size={18} color="var(--color-androgen)" className="twinkle absolute bottom-3 -left-5 [animation-delay:-1.2s]" />}
            {Math.round(v * 100)}<span className="text-[0.45em] align-[0.62em] ml-1">%</span>
          </p>
        </div>
        <div className="max-w-[60ch] pb-3">
          <p className="flex flex-wrap items-center gap-3">
            <span className="r-pill caps px-2.5 py-1 text-[12.5px]" style={{ background: B.bg, color: B.fg, border: `2px solid ${B.border}` }}>
              {a.band_label} {patient ? "likelihood" : "risk"}
            </span>
            <span className="text-[14px] text-ink-2">{patient ? "screening estimate of PCOS" : "estimated PCOS risk"}</span>
            <span className="text-[14px] font-medium">{a.screen_positive ? (patient ? "Worth seeing a doctor about" : "Screen-positive") : patient ? "Below the screening cut-off" : "Screen-negative"}</span>
          </p>
          <p className="mt-3 text-[15px] leading-relaxed text-ink-2">
            {patient
              ? `This is how likely the model thinks PCOS is, based on ${a.tier_label.toLowerCase()} information. It is not a diagnosis: a doctor diagnoses PCOS after ruling out other causes.`
              : `${a.tier_label} model. On 109 held-out patients this model caught ${pct(perf.recall)} of PCOS cases (${perf.tp} of ${perf.tp + perf.fn}) and ${pct(perf.precision)} of its positive calls were correct.`}
          </p>
          {a.phenotype && !patient && (
            <p className="mt-2 text-[14px]">
              Root-cause pattern: <span className="font-semibold">{a.phenotype}</span>
            </p>
          )}
        </div>
      </div>
      <DoseBar a={a} view={view} />
    </section>
  );
}

/* ---------------------------------------------------------------- panels */
function Panel({ title, children, className = "" }: { title: string; children: React.ReactNode; className?: string }) {
  return (
    <section className={`ui-panel min-w-0 border-t-2 border-ink pt-4 ${className}`}>
      <h2 className="caps text-[12px]">{title}</h2>
      <div className="mt-4">{children}</div>
    </section>
  );
}

function Drivers({ a, view }: { a: Assessment; view: View }) {
  const [open, setOpen] = useState<string | null>(a.key_drivers[0]?.domain ?? null);
  const up = a.drivers.filter((d) => d.contribution > 0 && d.share >= 0.02);
  const down = a.drivers.filter((d) => d.contribution < -0.005);
  const patient = view === "patient";
  const max = Math.max(...up.map((d) => d.share), 0.01);
  return (
    <Panel title={patient ? "What is driving it" : "Driver domains"}>
      <ul className="grid gap-1">
        {up.map((d) => {
          const D = dom(d.domain);
          const feats = a.top_features.filter((f) => f.domain === d.domain);
          const isOpen = open === d.domain;
          return (
            <li key={d.domain}>
              <button
                onClick={() => setOpen(isOpen ? null : d.domain)}
                aria-expanded={isOpen}
                disabled={patient || !feats.length}
                className="grid w-full grid-cols-[1fr_auto] items-center gap-x-3 gap-y-1.5 py-2 text-left enabled:hover:bg-hair-2/50"
              >
                <span className="text-[14.5px] font-medium leading-snug">{patient ? d.plain : d.domain}</span>
                <span className="text-[14px] font-semibold tabular-nums">{pct(d.share)}</span>
                <span className="r-pill col-span-2 h-2.5 overflow-hidden bg-hair-2">
                  <span className="grow block h-full" style={{ width: `${(d.share / max) * 100}%`, background: D.color }} />
                </span>
              </button>
              {isOpen && !patient && feats.length > 0 && (
                <table className="rise mb-3 w-full text-[13px]">
                  <tbody>
                    {feats.map((f) => (
                      <tr key={f.feature} className="border-b border-hair-2 last:border-0">
                        <td className="py-1.5 pr-2">{f.feature}</td>
                        <td className="py-1.5 pr-2 text-right tabular-nums font-medium">{String(f.value)}</td>
                        <td className={`py-1.5 text-right tabular-nums ${f.contribution >= 0 ? "text-ink" : "text-ovulatory"}`}>{pts(f.contribution)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </li>
          );
        })}
      </ul>
      {down.length > 0 && (
        <p className="mt-4 text-[12.5px] leading-snug text-ink-2">
          {patient ? "Pulled the estimate down: " : "Lowered the estimate: "}
          {down.map((d) => (patient ? d.plain : d.short)).join(", ")}.
        </p>
      )}
      {!patient && <p className="mt-3 text-[12px] text-ink-3">SHAP attributions on the explanation model, in probability points. Associations, not causes.</p>}
    </Panel>
  );
}

function Criterion({ on, assessed = true, label, detail }: { on: boolean; assessed?: boolean; label: string; detail: string }) {
  return (
    <li className="flex gap-3 py-2.5">
      <span
        className="r-pill mt-0.5 h-5 w-5 shrink-0"
        style={{ background: on ? "var(--color-ink)" : "transparent", border: `2px ${assessed ? "solid" : "dashed"} var(--color-ink)` }}
        aria-hidden
      />
      <span>
        <span className="block text-[14.5px] font-medium">{label} <span className="sr-only">{on ? "present" : assessed ? "absent" : "not assessed"}</span></span>
        <span className="block text-[12.5px] leading-snug text-ink-2">{detail}</span>
      </span>
    </li>
  );
}

function Rotterdam({ a, view }: { a: Assessment; view: View }) {
  const R = a.rotterdam;
  const patient = view === "patient";
  return (
    <Panel title={patient ? "Signs doctors look for" : "Rotterdam proxy"}>
      <ul className="divide-y divide-hair-2">
        <Criterion on={R.ovulatory_dysfunction} label={patient ? "Irregular periods" : "Ovulatory dysfunction"} detail={R.ovulatory_dysfunction ? "Irregular cycles reported" : "Regular cycles reported"} />
        <Criterion on={R.hyperandrogenism} label={patient ? "Extra hair, acne or hair thinning" : "Clinical hyperandrogenism"} detail={patient ? "From what you reported" : "Self-reported hirsutism, acne or hair loss; no testosterone in data"} />
        <Criterion on={R.pcom} assessed={R.pcom_assessed} label={patient ? "Many follicles on a scan or high AMH" : "Polycystic morphology"}
          detail={R.pcom_assessed ? (R.pcom ? "≥ 12 follicles in one ovary, or AMH above cohort 90th centile" : "Below the follicle and AMH cut-offs") : "Not assessed: needs ultrasound or AMH"} />
      </ul>
      <p className="mt-3 text-[14px]">
        <span className="font-semibold tabular-nums">{R.criteria_met} of 3</span>
        {patient ? " signs present." : R.phenotype ? ` met: phenotype ${R.phenotype} pattern.` : " met: fewer than two."}
      </p>
      <p className="mt-1 text-[12px] text-ink-3">{patient ? "Doctors look for two of these three, after ruling out other causes." : "Proxy only. Diagnosis needs two of three with mimics excluded."}</p>
    </Panel>
  );
}

function Flags({ a, view }: { a: Assessment; view: View }) {
  const patient = view === "patient";
  const exclude = a.flags.filter((f) => f.kind === "exclude");
  const rest = a.flags.filter((f) => f.kind !== "exclude");
  return (
    <Panel title={patient ? "Worth asking about" : "Clinical flags"}>
      {!a.flags.length && <p className="text-[14px] text-ink-2">No rule-based flags for these values.</p>}
      {exclude.length > 0 && (
        <div className="r-ui mb-4 bg-ink p-3.5 text-white">
          <p className="caps text-[11px] text-white/80">{patient ? "Other causes to check" : "Rule out first"}</p>
          <ul className="mt-1.5 grid gap-1 text-[13.5px]">{exclude.map((f) => <li key={f.text}>{f.text}</li>)}</ul>
        </div>
      )}
      <ul className="grid gap-2">
        {rest.map((f) => (
          <li key={f.text} className="flex gap-2.5 text-[13.5px] leading-snug">
            <span className="r-pill mt-1 h-2.5 w-2.5 shrink-0" style={{ background: dom(f.domain).color }} aria-hidden />
            <span>
              {f.kind === "urgent" && <span className="mr-1.5 bg-androgen px-1.5 py-0.5 text-[11px] font-semibold text-white">Confirm soon</span>}
              {f.text}
            </span>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

/* follicle fields: left and right ovary mirrored, one dot per follicle (phyllotaxis), cut-off ring at 12 */
function Ovary({ n, side }: { n: number; side: "L" | "R" }) {
  const dots = useMemo(() => {
    const out: [number, number][] = [];
    for (let i = 0; i < n; i++) {
      const r = 9.5 * Math.sqrt((i + 0.6) / Math.max(n, 12));
      const t = i * 2.39996;
      out.push([(side === "L" ? -1 : 1) * r * Math.cos(t), r * Math.sin(t)]);
    }
    return out;
  }, [n, side]);
  const over = n >= 12;
  return (
    <svg viewBox="-12 -12 24 24" className="h-full w-full" role="img" aria-label={`${side === "L" ? "Left" : "Right"} ovary: ${n} follicles`}>
      <circle r="11.4" fill={over ? "var(--color-ovarian)" : "var(--color-sheet)"} stroke="var(--color-ink)" strokeWidth="0.25" />
      {dots.map(([x, y], i) => <circle key={i} cx={x} cy={y} r="0.85" fill={over ? "#fff" : "var(--color-ovarian)"} />)}
    </svg>
  );
}

function Ovaries({ values, view }: { values: Record<string, number>; view: View }) {
  if (values.foll_l === undefined && values.foll_r === undefined) return null;
  const L = values.foll_l, R = values.foll_r;
  return (
    <Panel title={view === "patient" ? "Your scan" : "Follicle count"}>
      <div className="grid grid-cols-2 gap-6">
        {[["L", L, "Left"], ["R", R, "Right"]].map(([s, n, label]) => (
          <figure key={s as string} className="flex flex-col items-center">
            <div className="aspect-square w-full max-w-[150px]">{n !== undefined ? <Ovary n={n as number} side={s as "L" | "R"} /> : <div className="h-full rounded-full border-2 border-dashed border-hair" />}</div>
            <figcaption className="mt-2 text-center text-[13px]">
              {label as string} <span className="font-semibold tabular-nums">{n === undefined ? "—" : String(n)}</span>
            </figcaption>
          </figure>
        ))}
      </div>
      <p className="mt-3 text-[12px] text-ink-3">
        {view === "patient"
          ? "One dot per follicle your scan counted. A filled ovary has 12 or more, a common sign doctors look for."
          : "Filled ovary: ≥ 12 follicles (Rotterdam 2003). The 2023 guideline uses ≥ 20 per ovary with ≥ 8 MHz probes."}
      </p>
    </Panel>
  );
}

function SimilarCases({ a }: { a: Assessment }) {
  const fmt = (x: number | null, d = 1) => (x === null ? "—" : x.toFixed(d));
  return (
    <Panel title="Similar past patients">
      <p className="text-[14.5px]">
        <span className="font-semibold tabular-nums">{a.similar_pcos} of {a.similar_cases.length}</span> most similar training patients had PCOS.
      </p>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full min-w-[560px] text-[13px] tabular-nums">
          <thead>
            <tr className="border-b border-ink text-left text-[11.5px] text-ink-2">
              {["Similarity", "Outcome", "Age", "BMI", "Cycle", "Max follicles", "AMH", "LH/FSH"].map((h) => (
                <th key={h} scope="col" className="py-1.5 pr-3 font-medium">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {a.similar_cases.map((c) => (
              <tr key={c.patient_id} className="border-b border-hair-2">
                <td className="py-2 pr-3">
                  <span className="inline-flex items-center gap-2">
                    <span className="h-1.5 w-12 bg-hair-2"><span className="block h-full bg-ink" style={{ width: `${Math.max(0, c.similarity) * 100}%` }} /></span>
                    {c.similarity.toFixed(2)}
                  </span>
                </td>
                <td className="py-2 pr-3 font-medium">{c.pcos ? <span className="text-androgen">PCOS</span> : "No PCOS"}</td>
                <td className="py-2 pr-3">{fmt(c.age, 0)}</td>
                <td className="py-2 pr-3">{fmt(c.bmi)}</td>
                <td className="py-2 pr-3">{c.cycle_irregular === null ? "—" : c.cycle_irregular ? "Irregular" : "Regular"}</td>
                <td className="py-2 pr-3">{fmt(c.foll_max, 0)}</td>
                <td className="py-2 pr-3">{fmt(c.amh)}</td>
                <td className="py-2 pr-3">{fmt(c.lh_fsh, 2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-2 text-[12px] text-ink-3">Cosine similarity on the model&rsquo;s standardised inputs, searched over 432 training patients.</p>
    </Panel>
  );
}

/* ---------------------------------------------------------------- screen */
export function Result({ a, view, values, onEdit, onNew }: {
  a: Assessment; view: View; values: Record<string, number>; onEdit: () => void; onNew: () => void;
}) {
  const patient = view === "patient";
  const showOvaries = values.foll_l !== undefined || values.foll_r !== undefined;
  return (
    <div key={a.id}>
      <div className="no-print flex flex-wrap items-center gap-3 border-b border-hair pt-6 pb-4 text-[13.5px]">
        <button onClick={onEdit} className="r-pill border border-ink px-3.5 py-1.5 font-medium hover:bg-ink hover:text-white">Edit inputs</button>
        <button onClick={onNew} className="px-2 py-1.5 underline decoration-hair hover:decoration-ink">New assessment</button>
        <button onClick={() => window.print()} className="r-pill ml-auto bg-ink px-3.5 py-1.5 font-medium text-white hover:bg-ovarian">Save as PDF</button>
      </div>

      {a.warnings.length > 0 && (
        <div role="status" className="r-ui mt-5 border-2 border-metabolic bg-sheet p-3.5 text-[13.5px]">
          {a.warnings.map((w) => <p key={w}>{w}</p>)}
        </div>
      )}

      <RiskStrip a={a} view={view} />

      <div className={`mt-14 grid gap-x-10 gap-y-12 md:grid-cols-2 ${showOvaries ? "xl:grid-cols-4" : "xl:grid-cols-3"}`}>
        <Drivers a={a} view={view} />
        <Rotterdam a={a} view={view} />
        <Flags a={a} view={view} />
        {showOvaries && <Ovaries values={values} view={view} />}
      </div>

      {!patient && (
        <div className={`mt-12 grid gap-x-10 gap-y-12 ${a.imputed.length ? "lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]" : ""}`}>
          <SimilarCases a={a} />
          {a.imputed.length > 0 && (
          <Panel title="Inputs the model filled in">
            {(
              <>
                <p className="text-[14px]">
                  <span className="font-semibold tabular-nums">{a.imputed.length} of {a.n_tier_features}</span> inputs were not provided and were filled with training medians.
                </p>
                <p className="mt-2 text-[12.5px] leading-relaxed text-ink-2">{a.imputed.join(" · ")}</p>
              </>
            )}
          </Panel>
          )}
        </div>
      )}

      <Report key={`${a.id}-${view}`} a={a} view={view} />
    </div>
  );
}
