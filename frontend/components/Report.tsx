"use client";

import { Fragment, useEffect, useState } from "react";
import { Sparkle } from "./Shell";
import { streamReport, type Assessment, type Source, type View } from "@/lib/api";

type Row = { kind: "h" | "p" | "li" | "caveat"; text: string };

function parse(text: string): Row[] {
  return text.split("\n").map((l) => l.trim()).filter(Boolean).map((l) =>
    l.startsWith("## ") ? { kind: "h", text: l.slice(3) }
      : l.startsWith("- ") ? { kind: "li", text: l.slice(2) }
        : /^_.+_$/.test(l) ? { kind: "caveat", text: l.slice(1, -1) }
          : { kind: "p", text: l });
}

const citesIn = (t: string) => [...t.matchAll(/\[S(\d+)\]/g)].map((m) => Number(m[1]));

function Chip({ n, active, onCite }: { n: number; active: boolean; onCite: (n: number) => void }) {
  return (
    <button
      onClick={() => onCite(n)}
      onMouseEnter={() => onCite(n)}
      aria-label={`Source ${n}`}
      className={`r-pill mx-0.5 inline-flex h-[1.35em] min-w-[1.6em] items-center justify-center px-1 align-[0.1em] text-[0.72em] font-semibold tabular-nums transition-colors ${
        active ? "bg-ovarian text-white" : "bg-ink text-white hover:bg-ovarian"}`}
    >
      S{n}
    </button>
  );
}

function Inline({ text, onCite, active }: { text: string; onCite: (n: number) => void; active: number | null }) {
  return (
    <>
      {text.split(/(\*\*[^*]+\*\*|\[S\d+\])/g).map((p, i) => {
        if (/^\*\*[^*]+\*\*$/.test(p)) return <strong key={i} className="font-semibold">{p.slice(2, -2)}</strong>;
        const m = p.match(/^\[S(\d+)\]$/);
        if (m) return <Chip key={i} n={Number(m[1])} active={active === Number(m[1])} onCite={onCite} />;
        return <Fragment key={i}>{p}</Fragment>;
      })}
    </>
  );
}

function Note({ n, s, active, cited }: { n: number; s: Source; active: boolean; cited: boolean }) {
  return (
    <div className="grid grid-cols-[28px_1fr] gap-2 text-[12.5px] leading-snug">
      <span
        className={`r-pill flex h-5 items-center justify-center text-[11px] font-semibold tabular-nums ${
          !cited ? "border border-ink-3 text-ink-2" : active ? "bg-ovarian text-white" : "bg-ink text-white"}`}
      >
        S{n}
      </span>
      <span>
        <span className={`block font-semibold ${cited ? "text-ink" : "text-ink-2"}`}>{s.title}</span>
        {active && <span className="rise mt-1 block text-ink-2">{s.text}</span>}
        <span className="mt-0.5 block text-ink-2">
          {s.url ? <a href={s.url} target="_blank" rel="noreferrer" className="underline decoration-hair hover:text-ink">{s.citation}</a> : s.citation}
        </span>
      </span>
    </div>
  );
}

export function Report({ a, view }: { a: Assessment; view: View }) {
  const [text, setText] = useState("");
  const [state, setState] = useState<"streaming" | "done" | "error">("streaming");
  const [generator, setGenerator] = useState<string>("");
  const [note, setNote] = useState<string | null>(null);
  const [active, setActive] = useState<number | null>(null);

  useEffect(() => streamReport(a.id, view, (e) => {
    if (e.type === "delta") setText((t) => t + e.text);
    else if (e.type === "replace") setText(e.text);
    else {
      if (e.generator === "error") { setState("error"); return; }
      setGenerator(e.generator);
      if (e.fallback_reason) setNote(`The writer returned ${e.fallback_reason}, so the grounded template was used.`);
      setState("done");
    }
  }), [a.id, view]);

  const rows = parse(text);
  const seen = new Set<number>();
  const margin = rows.map((r) => citesIn(r.text).filter((n) => n >= 1 && n <= a.sources.length && !seen.has(n) && (seen.add(n), true)));
  const uncited = a.sources.map((s, i) => i + 1).filter((n) => !seen.has(n));
  const label = generator === "template" ? "Grounded template" : generator === "agent-sdk" ? "Claude (Agent SDK)" : generator === "api" ? "Claude (API)" : "";
  const grid = "grid gap-x-12 gap-y-2 lg:grid-cols-[minmax(0,68ch)_minmax(240px,1fr)]";

  return (
    <section className="ui-report print-break mt-16 border-t-[6px] border-ink pt-6" aria-labelledby="report-h">
      <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <h2 id="report-h" className="display flex items-start gap-2 text-[clamp(28px,3.4vw,40px)]">{view === "patient" ? "Your summary" : "Cited report"}{view === "patient" && <Sparkle size={20} className="twinkle mt-0.5" />}</h2>
        {label && <span className="text-[12.5px] text-ink-2">Written by: {label} · each source sits beside the line that cites it</span>}
      </div>

      <div className="mt-8 text-[15.5px] leading-[1.65]" aria-live="polite" aria-busy={state === "streaming"}>
        {state === "error" && (
          <p role="alert" className="text-[14.5px] text-androgen">The report could not be loaded. Check that the API is running on port 8000, then reopen the result.</p>
        )}
        {state !== "error" && !text && <p className="stream-caret text-[15px] text-ink-2">Retrieving sources and writing</p>}
        {rows.map((r, i) => (
          <div key={i} className={`${grid} ${r.kind === "h" ? "mt-7 first:mt-0" : ""}`}>
            <div className={state === "streaming" && i === rows.length - 1 ? "stream-caret" : ""}>
              {r.kind === "h" && <h3 className="text-[19px] font-semibold tracking-tight">{r.text}</h3>}
              {r.kind === "p" && <p className="my-1.5"><Inline text={r.text} onCite={setActive} active={active} /></p>}
              {r.kind === "li" && (
                <p className="my-1.5 grid grid-cols-[14px_1fr] gap-2">
                  <span className="r-pill mt-[0.6em] h-1.5 w-1.5 bg-ink" aria-hidden />
                  <span><Inline text={r.text} onCite={setActive} active={active} /></span>
                </p>
              )}
              {r.kind === "caveat" && <p className="mt-5 border-t border-hair pt-3 text-[13px] italic text-ink-2">{r.text}</p>}
            </div>
            <aside aria-label={margin[i].length ? "Sources cited here" : undefined} className={`grid content-start gap-3 ${margin[i].length ? "mb-3 border-l border-ink pl-4 lg:mb-0 lg:pt-1.5" : "hidden lg:block"}`}>
              {margin[i].map((n) => <Note key={n} n={n} s={a.sources[n - 1]} active={active === n} cited />)}
            </aside>
          </div>
        ))}
        {state === "done" && uncited.length > 0 && (
          <div className={`${grid} mt-8`}>
            <div />
            <div className="border-l border-hair pl-4">
              <h3 className="text-[12.5px] font-semibold text-ink-2">Also retrieved, not cited</h3>
              <div className="mt-2.5 grid gap-3">
                {uncited.map((n) => <Note key={n} n={n} s={a.sources[n - 1]} active={false} cited={false} />)}
              </div>
            </div>
          </div>
        )}
        {note && <p className="mt-4 text-[12.5px] text-ink-2">{note}</p>}
      </div>
    </section>
  );
}
