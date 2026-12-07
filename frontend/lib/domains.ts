// One flat colour field per driver domain. Text on ochre and grey fields is ink; everything else carries white.
export const DOMAIN: Record<string, { color: string; ink: string; short: string }> = {
  "Ovarian morphology / AMH": { color: "var(--color-ovarian)", ink: "var(--on-ovarian)", short: "Ovarian / AMH" },
  "Metabolic / insulin resistance": { color: "var(--color-metabolic)", ink: "var(--on-metabolic)", short: "Metabolic" },
  "Hyperandrogenism (clinical)": { color: "var(--color-androgen)", ink: "var(--on-androgen)", short: "Androgen" },
  "Ovulatory / menstrual dysfunction": { color: "var(--color-ovulatory)", ink: "var(--on-ovulatory)", short: "Ovulatory" },
  "Neuroendocrine (LH/FSH axis)": { color: "var(--color-neuro)", ink: "var(--on-neuro)", short: "LH/FSH axis" },
  "Thyroid / prolactin (differentials)": { color: "var(--color-thyroid)", ink: "var(--on-thyroid)", short: "Thyroid / PRL" },
  Lifestyle: { color: "var(--color-lifestyle)", ink: "var(--on-lifestyle)", short: "Lifestyle" },
  "Other / general": { color: "var(--color-other)", ink: "var(--on-other)", short: "Other" },
};

export const dom = (d: string) => DOMAIN[d] ?? DOMAIN["Other / general"];

export const pct = (x: number, digits = 0) => `${(x * 100).toFixed(digits)}%`;

export const BAND_STYLE: Record<string, { bg: string; fg: string; border: string }> = {
  high: { bg: "var(--band-high)", fg: "var(--on-band-high)", border: "var(--band-high)" },
  elevated: { bg: "var(--color-metabolic)", fg: "var(--color-ink)", border: "var(--color-metabolic)" },
  borderline: { bg: "transparent", fg: "var(--color-ink)", border: "var(--color-ink)" },
  low: { bg: "var(--color-ovulatory)", fg: "var(--on-ovulatory)", border: "var(--color-ovulatory)" },
};
