"use client";

import { useEffect, useState, useSyncExternalStore } from "react";
import { assess, getSchema, type Assessment, type Schema, type View } from "@/lib/api";
import { Shell } from "@/components/Shell";
import { Intake } from "@/components/Intake";
import { Result } from "@/components/Result";

function subscribeView(cb: () => void) {
  window.addEventListener("pcos-view", cb);
  window.addEventListener("storage", cb);
  return () => { window.removeEventListener("pcos-view", cb); window.removeEventListener("storage", cb); };
}
function readView(): View {
  return localStorage.getItem("pcos-view") === "patient" ? "patient" : "clinician";
}

export default function Home() {
  const view = useSyncExternalStore(subscribeView, readView, () => "clinician" as View);
  const [schema, setSchema] = useState<Schema | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [values, setValues] = useState<Record<string, number>>({});
  const [result, setResult] = useState<Assessment | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getSchema().then(setSchema).catch(() => setLoadError(true));
  }, []);

  const changeView = (v: View) => { localStorage.setItem("pcos-view", v); window.dispatchEvent(new Event("pcos-view")); };

  const run = async () => {
    setBusy(true); setError(null);
    try {
      const r = await assess(values);
      setResult(r);
      window.scrollTo({ top: 0 });
    } catch (e) {
      setError(e instanceof Error ? e.message : "The assessment could not run.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Shell view={view} onView={changeView}>
      {loadError ? (
        <div className="max-w-[60ch] pt-16">
          <h1 className="display text-[40px]">The model service is not running</h1>
          <p className="mt-4 text-[15.5px] leading-relaxed text-ink-2">
            Start it from the <code className="bg-sheet px-1">backend</code> folder with{" "}
            <code className="bg-sheet px-1">uv run uvicorn app:app --port 8000</code>, then reload this page.
          </p>
        </div>
      ) : !schema ? (
        <p className="pt-16 text-ink-2">Loading the intake form…</p>
      ) : result ? (
        <Result
          a={result}
          view={view}
          values={values}
          onEdit={() => setResult(null)}
          onNew={() => { setResult(null); setValues({}); }}
        />
      ) : (
        <Intake schema={schema} view={view} values={values} setValues={setValues} onSubmit={run} busy={busy} error={error} />
      )}
    </Shell>
  );
}
