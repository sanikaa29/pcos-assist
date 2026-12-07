"use client";

import Link from "next/link";
import type { View } from "@/lib/api";

export function Mark({ size = 22, round = false }: { size?: number; round?: boolean }) {
  // three flat fields, composed from parts; bubbles in the patient world
  return (
    <svg width={size} height={size} viewBox="0 0 22 22" aria-hidden="true">
      <rect x="0" y="0" width="13" height="13" rx={round ? 6.5 : 0} fill="var(--color-ovarian)" />
      <rect x="13" y="0" width="9" height="9" rx={round ? 4.5 : 0} fill="var(--color-metabolic)" />
      <rect x="9" y="13" width="13" height="9" rx={round ? 4.5 : 0} fill="var(--color-androgen)" />
    </svg>
  );
}

/* four-point sparkle, authored geometry */
export function Sparkle({ size = 22, color = "var(--color-ovarian)", className = "" }: { size?: number; color?: string; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" className={className}>
      <path d="M12 0c.9 6.6 4.8 10.6 12 12-7.2 1.4-11.1 5.4-12 12-.9-6.6-4.8-10.6-12-12C7.2 10.6 11.1 6.6 12 0z" fill={color} />
    </svg>
  );
}

export function Shell({
  view,
  onView,
  children,
  active = "assess",
}: {
  view?: View;
  onView?: (v: View) => void;
  children: React.ReactNode;
  active?: "assess" | "model";
}) {
  const patient = view === "patient";
  return (
    <div data-view={patient ? "patient" : "clinician"} className="theme-root flex min-h-full flex-1 flex-col">
      <header className="bg-band text-white">
        <div className="mx-auto flex max-w-[1320px] flex-wrap items-center gap-x-6 gap-y-2 px-5 py-3.5 sm:px-8">
          <Link href="/" className="flex items-center gap-3 no-underline" aria-label="PCOS·AI home">
            <Mark round={patient} />
            <span className="display text-[22px] tracking-tight">PCOS·AI</span>
          </Link>
          <nav className="flex items-center gap-4 text-[14px] sm:gap-5 no-print" aria-label="Main">
            <Link href="/" className={`py-1 ${active === "assess" ? "border-b-2 border-white" : "text-white/70 hover:text-white"}`}>
              Assessment
            </Link>
            <Link href="/model" className={`py-1 ${active === "model" ? "border-b-2 border-white" : "text-white/70 hover:text-white"}`}>
              Model card
            </Link>
          </nav>
          {view && onView && (
            <div role="radiogroup" aria-label="Who is reading" className="r-pill no-print flex w-full overflow-hidden border border-white/40 text-[13px] sm:ml-auto sm:w-auto">
              {(["clinician", "patient"] as View[]).map((v) => (
                <button
                  key={v}
                  role="radio"
                  aria-checked={view === v}
                  onClick={() => onView(v)}
                  className={`flex-1 px-3.5 py-1.5 capitalize transition-colors sm:flex-none ${
                    view === v ? "bg-white text-ink font-semibold" : "text-white/80 hover:bg-white/10"
                  }`}
                >
                  {v === "clinician" ? "Clinician" : "Patient"}
                </button>
              ))}
            </div>
          )}
        </div>
      </header>
      <main className="mx-auto w-full max-w-[1320px] flex-1 px-5 pb-20 sm:px-8">{children}</main>
      <footer className="border-t border-hair">
        <div className="mx-auto flex max-w-[1320px] flex-wrap gap-x-8 gap-y-1 px-5 py-5 text-[12.5px] text-ink-2 sm:px-8">
          <span>Research decision support. Not a diagnostic device.</span>
          <span>Trained on 432 women from 10 hospitals in Kerala, India (Kaggle PCOS). No testosterone in the data.</span>
          <span className="sm:ml-auto">Team PCOS-AI · mid-checkpoint build</span>
        </div>
      </footer>
    </div>
  );
}
