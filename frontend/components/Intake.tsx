"use client";

import { useMemo, useState } from "react";
import type { Field, Schema, View } from "@/lib/api";
import { pct } from "@/lib/domains";
import { Sparkle } from "./Shell";

type Values = Record<string, number>;

const GROUPS: Record<string, { title: string; note?: string }> = {
  body: { title: "Body" },
  cycle: { title: "Menstrual cycle" },
  symptoms: { title: "Symptoms" },
  lifestyle: { title: "Lifestyle" },
  vitals: { title: "Vitals" },
  history: { title: "History" },
  hormones: { title: "Hormones" },
  other_labs: { title: "Other blood tests" },
  ultrasound: { title: "Pelvic ultrasound" },
};

const TIER_ORDER = ["clinical", "clinical_lab", "clinical_usg", "full"] as const;

export function tierFor(v: Values, fields: Field[]) {
  const lab = fields.some((f) => f.tier === "lab" && v[f.name] !== undefined);
  const usg = fields.some((f) => f.tier === "usg" && v[f.name] !== undefined);
  return lab && usg ? "full" : lab ? "clinical_lab" : usg ? "clinical_usg" : "clinical";
}

function outOfRange(f: Field, x: number | undefined) {
  return f.kind === "number" && x !== undefined && (x < (f.min ?? -Infinity) || x > (f.max ?? Infinity));
}

function NumberField({ f, value, onChange }: { f: Field; value?: number; onChange: (v?: number) => void }) {
  const [raw, setRaw] = useState(value === undefined ? "" : String(value));
  const bad = outOfRange(f, value);
  const id = `f-${f.name}`;
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-[13.5px] font-medium text-ink">
        {f.label}
        {f.required && <span className="text-androgen" aria-hidden> *</span>}
      </label>
      <div className={`r-ui flex items-stretch overflow-hidden border bg-sheet transition-colors focus-within:border-ink ${bad ? "border-androgen" : "border-hair"}`}>
        <input
          id={id}
          inputMode="decimal"
          type="number"
          step={f.step ?? "any"}
          value={raw}
          onChange={(e) => {
            setRaw(e.target.value);
            const n = e.target.value === "" ? undefined : Number(e.target.value);
            onChange(n === undefined || Number.isNaN(n) ? undefined : n);
          }}
          aria-invalid={bad}
          aria-describedby={f.hint || bad ? `${id}-h` : undefined}
          className="w-full min-w-0 bg-transparent px-3 py-2 text-[15px] tabular-nums outline-none placeholder:text-ink-3"
          placeholder={f.min !== undefined ? `${f.min}–${f.max}` : ""}
        />
        {f.unit && <span className="flex items-center whitespace-nowrap border-l border-hair-2 px-2.5 text-[12.5px] text-ink-2">{f.unit}</span>}
      </div>
      {(f.hint || bad) && (
        <p id={`${id}-h`} className={`text-[12px] leading-snug ${bad ? "text-androgen" : "text-ink-2"}`}>
          {bad ? `Outside ${f.min}–${f.max} ${f.unit ?? ""}; this value will be ignored.` : f.hint}
        </p>
      )}
    </div>
  );
}

function Segmented({ f, value, onChange }: { f: Field; value?: number; onChange: (v?: number) => void }) {
  const opts = f.kind === "bool" ? [{ value: 1, label: "Yes" }, { value: 0, label: "No" }] : f.options ?? [];
  return (
    <div className="flex flex-col gap-1">
      <span id={`l-${f.name}`} className="text-[13.5px] font-medium">
        {f.label}
        {f.required && <span className="text-androgen" aria-hidden> *</span>}
      </span>
      <div role="radiogroup" aria-labelledby={`l-${f.name}`} className="r-pill flex w-fit overflow-hidden border border-hair bg-sheet">
        {opts.map((o) => {
          const on = value === o.value;
          return (
            <button
              type="button"
              key={o.value}
              role="radio"
              aria-checked={on}
              onClick={() => onChange(on && !f.required ? undefined : o.value)}
              className={`min-w-16 px-3.5 py-1.5 text-[14px] transition-colors ${on ? "bg-ink text-white" : "hover:bg-hair-2"}`}
            >
              {o.label}
            </button>
          );
        })}
      </div>
      {f.hint && <p className="text-[12px] leading-snug text-ink-2">{f.hint}</p>}
    </div>
  );
}

function SelectField({ f, value, onChange }: { f: Field; value?: number; onChange: (v?: number) => void }) {
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={`f-${f.name}`} className="text-[13.5px] font-medium">{f.label}</label>
      <select
        id={`f-${f.name}`}
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value === "" ? undefined : Number(e.target.value))}
        className="r-ui w-40 border border-hair bg-sheet px-3 py-2 text-[15px] focus:border-ink"
      >
        <option value="">Not recorded</option>
        {f.options?.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </div>
  );
}

function Input({ f, values, set, epoch }: { f: Field; values: Values; set: (k: string, v?: number) => void; epoch: number }) {
  const on = (v?: number) => set(f.name, v);
  if (f.kind === "number") return <NumberField key={`${f.name}-${epoch}`} f={f} value={values[f.name]} onChange={on} />;
  if (f.kind === "choice" && (f.options?.length ?? 0) > 3) return <SelectField f={f} value={values[f.name]} onChange={on} />;
  return <Segmented f={f} value={values[f.name]} onChange={on} />;
}

function Group({ name, fields, values, set, epoch, cols = "sm:grid-cols-3" }: { name: string; fields: Field[]; values: Values; set: (k: string, v?: number) => void; epoch: number; cols?: string }) {
  const fs = fields.filter((f) => f.group === name);
  if (!fs.length) return null;
  return (
    <fieldset className="grid gap-x-5 gap-y-4 pt-1">
      <legend className="caps mb-3 text-[11.5px] text-ink-2">{GROUPS[name].title}</legend>
      <div className={`grid grid-cols-1 gap-x-5 gap-y-4 ${cols}`}>
        {fs.map((f) => <Input key={f.name} f={f} values={values} set={set} epoch={epoch} />)}
      </div>
    </fieldset>
  );
}

function Fold({ title, summary, open, onToggle, children, accent }: {
  title: string; summary: string; open: boolean; onToggle: () => void; children: React.ReactNode; accent: string;
}) {
  return (
    <section className="ui-rule border-t border-ink">
      <button type="button" onClick={onToggle} aria-expanded={open} className="group flex w-full items-center gap-4 py-4 text-left">
        <span className="r-pill h-5 w-5 shrink-0" style={{ background: open ? accent : "transparent", outline: `1.5px solid ${accent}`, outlineOffset: -1.5 }} aria-hidden />
        <span className="flex flex-col">
          <span className="text-[19px] font-semibold tracking-tight">{title}</span>
          <span className="text-[13px] text-ink-2">{summary}</span>
        </span>
        <span className="ml-auto text-[13px] font-medium underline decoration-hair group-hover:decoration-ink">{open ? "Remove" : "Add"}</span>
      </button>
      {open && <div className="rise grid gap-7 pb-8">{children}</div>}
    </section>
  );
}

export function Intake({
  schema, view, values, setValues, onSubmit, busy, error,
}: {
  schema: Schema; view: View; values: Values; setValues: (v: Values) => void; onSubmit: () => void; busy: boolean; error: string | null;
}) {
  const fields = schema.fields;
  const hasLab = fields.some((f) => f.tier === "lab" && values[f.name] !== undefined);
  const hasUsg = fields.some((f) => f.tier === "usg" && values[f.name] !== undefined);
  const [labOpen, setLabOpen] = useState(hasLab);
  const [usgOpen, setUsgOpen] = useState(hasUsg);
  const [moreOpen, setMoreOpen] = useState(false);
  const [epoch, setEpoch] = useState(0); // bumps when values are replaced wholesale, so number fields re-read them
  const replaceAll = (v: Values) => { setValues(v); setEpoch((e) => e + 1); };

  const set = (k: string, v?: number) => {
    const next = { ...values };
    if (v === undefined) delete next[k];
    else next[k] = v;
    setValues(next);
  };
  const clearTier = (tier: "lab" | "usg") => {
    const next = { ...values };
    fields.filter((f) => f.tier === tier).forEach((f) => delete next[f.name]);
    setValues(next);
  };

  const tier = tierFor(values, fields);
  const perf = schema.tiers[tier];
  const missing = fields.filter((f) => f.required && values[f.name] === undefined);

  const derived = useMemo(() => {
    const d: { label: string; value: string }[] = [];
    if (values.weight_kg && values.height_cm) d.push({ label: "BMI", value: (values.weight_kg / (values.height_cm / 100) ** 2).toFixed(1) });
    if (values.waist_cm && values.hip_cm) d.push({ label: "Waist : hip", value: (values.waist_cm / values.hip_cm).toFixed(2) });
    if (values.lh && values.fsh) d.push({ label: "LH : FSH", value: (values.lh / values.fsh).toFixed(2) });
    if (values.foll_l !== undefined && values.foll_r !== undefined) d.push({ label: "Follicles, total", value: String(values.foll_l + values.foll_r) });
    return d;
  }, [values]);

  const patient = view === "patient";

  return (
    <div>
    <div className="grid gap-10 pt-10 lg:grid-cols-[minmax(0,1fr)_360px] lg:gap-14">
      <form
        className="min-w-0"
        onSubmit={(e) => {
          e.preventDefault();
          if (!missing.length) onSubmit();
        }}
        aria-describedby="intake-intro"
      >
        <h1 className="display flex items-start gap-3 text-[clamp(34px,5vw,56px)]">{patient ? "Check your PCOS risk" : "New PCOS screen"}{patient && <Sparkle size={30} className="twinkle mt-1 shrink-0" />}</h1>
        <p id="intake-intro" className="mt-4 max-w-[62ch] text-[15.5px] leading-relaxed text-ink-2">
          {patient
            ? "Enter what you know. Only age, height, weight and your cycle are needed; blood tests and scan results make the estimate sharper. Nothing you enter is stored."
            : "Start with clinical findings. Add labs or ultrasound when you have them: the app runs the model trained on exactly that set of tests and shows how well it performed on held-out patients. Nothing is stored."}
        </p>

        <ol className="mt-8 grid grid-cols-3 gap-1.5" aria-label="Intake steps">
          {[
            { label: "Clinical", note: "Required", on: missing.length === 0, color: "var(--color-ink)", href: "#step-clinical" },
            { label: "Labs", note: hasLab ? "Added" : "Optional", on: hasLab, color: "var(--color-neuro)", href: "#step-labs" },
            { label: "Ultrasound", note: hasUsg ? "Added" : "Optional", on: hasUsg, color: "var(--color-ovarian)", href: "#step-usg" },
          ].map((s) => (
            <li key={s.label}>
              <a href={s.href} className="block no-underline">
                <span className="r-pill block h-2" style={{ background: s.on ? s.color : "var(--color-hair-2)" }} />
                <span className="mt-1.5 block text-[13.5px] font-semibold">{s.label}</span>
                <span className="block text-[12px] text-ink-2">{s.note}</span>
              </a>
            </li>
          ))}
        </ol>

        <div id="step-clinical" className="ui-rule mt-8 grid scroll-mt-6 gap-8 border-t border-ink pt-7">
          <Group epoch={epoch} name="body" fields={fields} values={values} set={set} cols="sm:grid-cols-3" />
          <Group epoch={epoch} name="cycle" fields={fields} values={values} set={set} cols="sm:grid-cols-2" />
          <Group epoch={epoch} name="symptoms" fields={fields} values={values} set={set} cols="sm:grid-cols-2" />
          <Group epoch={epoch} name="lifestyle" fields={fields} values={values} set={set} cols="sm:grid-cols-2" />
          <div>
            <button type="button" onClick={() => setMoreOpen(!moreOpen)} aria-expanded={moreOpen} className="text-[13.5px] font-medium underline decoration-hair underline-offset-4 hover:decoration-ink">
              {moreOpen ? "Hide vitals and history" : "Add vitals and history (optional)"}
            </button>
            {moreOpen && (
              <div className="rise mt-6 grid gap-8">
                <Group epoch={epoch} name="vitals" fields={fields} values={values} set={set} cols="sm:grid-cols-4" />
                <Group epoch={epoch} name="history" fields={fields} values={values} set={set} cols="sm:grid-cols-4" />
              </div>
            )}
          </div>
        </div>

        <div className="mt-10">
          <div id="step-labs" className="scroll-mt-6" />
          <Fold
            title={patient ? "I have blood test results" : "Laboratory results"}
            summary="FSH, LH, AMH, TSH, prolactin, progesterone, vitamin D, glucose"
            open={labOpen}
            accent="var(--color-neuro)"
            onToggle={() => { if (labOpen) clearTier("lab"); setLabOpen(!labOpen); }}
          >
            <Group epoch={epoch} name="hormones" fields={fields} values={values} set={set} cols="sm:grid-cols-3" />
            <Group epoch={epoch} name="other_labs" fields={fields} values={values} set={set} cols="sm:grid-cols-3" />
          </Fold>
          <div id="step-usg" className="scroll-mt-6" />
          <Fold
            title={patient ? "I have a pelvic scan report" : "Ultrasound"}
            summary="Follicle count and size per ovary, endometrium"
            open={usgOpen}
            accent="var(--color-ovarian)"
            onToggle={() => { if (usgOpen) clearTier("usg"); setUsgOpen(!usgOpen); }}
          >
            <Group epoch={epoch} name="ultrasound" fields={fields} values={values} set={set} cols="sm:grid-cols-2" />
          </Fold>
          <div className="ui-rule border-t border-ink" />
        </div>
      </form>


      <aside className="lg:sticky lg:top-6 lg:self-start lg:pb-0" aria-label="Which model will run">
        <div className="ui-card bg-sheet">
          <div className="border-b border-hair px-5 pt-5 pb-4">
            <h2 className="text-[21px] font-semibold tracking-tight">Runs: {perf.label}</h2>
            <ol className="mt-4 grid grid-cols-4 gap-1" aria-label="Model tiers">
              {TIER_ORDER.map((t) => (
                <li key={t} className="flex flex-col gap-1.5">
                  <span className="h-2.5" style={{ background: t === tier ? "var(--color-ink)" : "var(--color-hair-2)" }} />
                  <span className={`text-[11px] leading-tight ${t === tier ? "font-semibold text-ink" : "text-ink-3"}`}>
                    {schema.tiers[t].label.replace("Clinical + labs + ultrasound", "Full").replace("Clinical + ", "+ ")}
                  </span>
                </li>
              ))}
            </ol>
          </div>
          <dl className="grid grid-cols-3 border-b border-hair">
            {[
              ["Caught", perf.recall, "of PCOS cases"],
              ["Right", perf.precision, "of positive calls"],
              ["AUC", perf.roc_auc, "ranking"],
            ].map(([k, v, s]) => (
              <div key={k as string} className="border-r border-hair px-4 py-3 last:border-r-0">
                <dt className="text-[11.5px] text-ink-2">{k as string}</dt>
                <dd className="text-[24px] font-semibold tabular-nums tracking-tight">{k === "AUC" ? (v as number).toFixed(2) : pct(v as number)}</dd>
                <dd className="text-[11px] leading-tight text-ink-3">{s as string}</dd>
              </div>
            ))}
          </dl>
          <p className="px-5 py-3 text-[12.5px] leading-snug text-ink-2">
            On 109 held-out patients.{" "}
            {tier === "clinical" || tier === "clinical_lab"
              ? `Without ultrasound, expect more false alarms: ${Math.round((1 - perf.precision) * 100)} in 100 positive calls were not PCOS.`
              : "Ultrasound follicle counts are part of how PCOS is defined, which lifts these scores."}
          </p>
          {derived.length > 0 && (
            <dl className="grid grid-cols-2 gap-px border-t border-hair bg-hair-2">
              {derived.map((d) => (
                <div key={d.label} className="bg-sheet px-5 py-2.5">
                  <dt className="text-[11.5px] text-ink-2">{d.label}</dt>
                  <dd className="text-[17px] font-semibold tabular-nums">{d.value}</dd>
                </div>
              ))}
            </dl>
          )}
          <div className="border-t border-hair p-5">
            {error && <p role="alert" className="mb-3 text-[13px] text-androgen">{error}</p>}
            <button
              type="button"
              onClick={onSubmit}
              disabled={busy || missing.length > 0}
              className="r-pill w-full bg-ink px-5 py-3.5 text-[15.5px] font-semibold text-white transition-colors hover:bg-ovarian disabled:cursor-not-allowed disabled:bg-ink-3"
            >
              {busy ? "Assessing…" : patient ? "See my estimate" : "Run assessment"}
            </button>
            {missing.length > 0 && (
              <p className="mt-2.5 text-[12.5px] text-ink-2">Still needed: {missing.map((f) => f.label.toLowerCase()).join(", ")}.</p>
            )}
          </div>
        </div>

        <div className="mt-6 no-print">
          <h2 className="caps text-[11.5px] text-ink-2">Try a test-set patient</h2>
          <p className="mt-1 text-[12.5px] leading-snug text-ink-3">Real records from the public held-out set, never seen in training.</p>
          <div className="mt-3 flex flex-wrap gap-2">
            {schema.examples.map((ex) => (
              <button
                key={ex.patient_id}
                type="button"
                onClick={() => {
                  replaceAll(ex.inputs);
                  setLabOpen(Object.keys(ex.inputs).some((k) => fields.find((f) => f.name === k)?.tier === "lab"));
                  setUsgOpen(Object.keys(ex.inputs).some((k) => fields.find((f) => f.name === k)?.tier === "usg"));
                }}
                className="r-pill border border-ink px-3 py-1.5 text-[13px] transition-colors hover:bg-ink hover:text-white"
              >
                {ex.label}
              </button>
            ))}
            {Object.keys(values).length > 0 && (
              <button type="button" onClick={() => { replaceAll({}); setLabOpen(false); setUsgOpen(false); }} className="px-2 py-1.5 text-[13px] text-ink-2 underline decoration-hair hover:text-ink">
                Clear form
              </button>
            )}
          </div>
        </div>
      </aside>
    </div>
      <div className="no-print sticky bottom-0 z-20 -mx-5 sm:-mx-8 flex items-center gap-3 border-t border-ink bg-sheet px-5 py-3 lg:hidden">
        <span className="min-w-0 flex-1 text-[12.5px] leading-tight">
          <span className="block font-semibold">{perf.label}</span>
          <span className="text-ink-2">{missing.length ? `Needs ${missing.map((f) => f.label.toLowerCase()).join(", ")}` : `Catches ${pct(perf.recall)} of cases`}</span>
        </span>
        <button type="button" onClick={onSubmit} disabled={busy || missing.length > 0}
          className="r-pill bg-ink px-4 py-2.5 text-[14.5px] font-semibold text-white disabled:bg-ink-3">
          {busy ? "Assessing…" : patient ? "See estimate" : "Run"}
        </button>
      </div>
    </div>
  );
}
