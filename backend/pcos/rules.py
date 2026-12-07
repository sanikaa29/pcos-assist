"""Fixed guideline-style rule layer: flags, Rotterdam proxy, risk bands, retrieval queries and next steps."""
from __future__ import annotations

import math

PCOM_FNPO = 12  # follicles per ovary for the PCOM flag (Rotterdam 2003 = 12; 2023 guideline = 20 with >= 8 MHz probes)


def _ok(v) -> bool:
    return v is not None and not (isinstance(v, float) and math.isnan(v))


def clinical_flags(r: dict, amh_high: float) -> list[dict]:
    """Indicative only; reference ranges differ between labs."""
    f: list[dict] = []
    v = lambda k: r.get(k)  # noqa: E731
    add = lambda dom, text, kind="watch": f.append(dict(domain=dom, text=text, kind=kind))  # noqa: E731
    if _ok(v("bmi")):
        if v("bmi") >= 30: add("Metabolic / insulin resistance", f"BMI {v('bmi'):.1f}: obesity range")
        elif v("bmi") >= 25: add("Metabolic / insulin resistance", f"BMI {v('bmi'):.1f}: overweight range")
        elif v("bmi") >= 23: add("Metabolic / insulin resistance", f"BMI {v('bmi'):.1f}: raised-risk range for Asian populations (WHO 2004)")
    if _ok(v("whr")) and v("whr") > 0.85: add("Metabolic / insulin resistance", f"Waist:hip {v('whr'):.2f} > 0.85 (central adiposity, WHO)")
    if _ok(v("rbs")) and v("rbs") >= 200: add("Metabolic / insulin resistance", f"Random glucose {v('rbs'):.0f} mg/dL: diabetes range, needs confirmation", "urgent")
    elif _ok(v("rbs")) and v("rbs") >= 140: add("Metabolic / insulin resistance", f"Random glucose {v('rbs'):.0f} mg/dL: check glycaemic status (OGTT)")
    if v("skin_darkening") == 1: add("Metabolic / insulin resistance", "Skin darkening (possible acanthosis nigricans, a sign of insulin resistance)")
    if _ok(v("lh_fsh")) and v("lh_fsh") >= 2: add("Neuroendocrine (LH/FSH axis)", f"LH/FSH {v('lh_fsh'):.2f} ≥ 2")
    if _ok(v("amh")) and v("amh") > amh_high: add("Ovarian morphology / AMH", f"AMH {v('amh'):.1f} ng/mL (above 90th percentile of non-PCOS in this cohort)")
    if _ok(v("foll_max")) and v("foll_max") >= PCOM_FNPO: add("Ovarian morphology / AMH", f"{v('foll_max'):.0f} follicles in one ovary (≥ {PCOM_FNPO})")
    if v("cycle_irregular") == 1: add("Ovulatory / menstrual dysfunction", "Irregular cycles")
    sx = [n for n, k in (("excess hair growth", "hair_growth"), ("acne", "pimples"), ("hair loss", "hair_loss")) if v(k) == 1]
    if sx: add("Hyperandrogenism (clinical)", "Self-reported " + ", ".join(sx))
    if _ok(v("tsh")) and (v("tsh") > 4.5 or v("tsh") < 0.4):
        add("Thyroid / prolactin (differentials)", f"TSH {v('tsh'):.2f} mIU/L outside ~0.4–4.5: exclude thyroid disease", "exclude")
    if _ok(v("prl")) and v("prl") > 25:
        add("Thyroid / prolactin (differentials)", f"Prolactin {v('prl'):.1f} ng/mL > 25: exclude hyperprolactinaemia", "exclude")
    if _ok(v("vitd3")) and v("vitd3") < 20: add("Other / general", f"Vitamin D3 {v('vitd3'):.1f} ng/mL (< 20, deficient range)")
    if v("fast_food") == 1 and v("reg_exercise") == 0: add("Lifestyle", "Frequent fast food and no regular exercise")
    return f


def rotterdam_proxy(r: dict, amh_high: float) -> dict:
    ha = any(r.get(k) == 1 for k in ("hair_growth", "hair_loss", "pimples"))
    od = r.get("cycle_irregular") == 1
    pcom_known = _ok(r.get("foll_max")) or _ok(r.get("amh"))
    pcom = (_ok(r.get("foll_max")) and r["foll_max"] >= PCOM_FNPO) or (_ok(r.get("amh")) and r["amh"] > amh_high)
    ph = {(1, 1, 1): "A", (1, 1, 0): "B", (1, 0, 1): "C", (0, 1, 1): "D"}.get((int(ha), int(od), int(bool(pcom))))
    return dict(hyperandrogenism=bool(ha), ovulatory_dysfunction=bool(od), pcom=bool(pcom), pcom_assessed=bool(pcom_known),
                criteria_met=int(ha) + int(od) + int(bool(pcom)), phenotype=ph)


def band(p: float, thresh: float) -> str:
    if p >= max(0.75, thresh + 0.15): return "high"
    if p >= thresh: return "elevated"
    return "borderline" if p >= 0.6 * thresh else "low"


BAND_LABEL = {"high": "High", "elevated": "Elevated", "borderline": "Borderline", "low": "Low"}

DOMAIN_QUERY = {
    "Metabolic / insulin resistance": "insulin resistance hyperinsulinaemia obesity metabolic screening glucose test",
    "Lifestyle": "lifestyle diet physical activity weight loss management",
    "Hyperandrogenism (clinical)": "hirsutism acne hair loss hyperandrogenism testosterone assessment",
    "Neuroendocrine (LH/FSH axis)": "LH FSH ratio GnRH pulse neuroendocrine",
    "Ovarian morphology / AMH": "polycystic ovarian morphology follicle number AMH",
    "Ovulatory / menstrual dysfunction": "irregular menstrual cycles anovulation endometrial risk",
    "Thyroid / prolactin (differentials)": "exclude thyroid disease hyperprolactinaemia",
    "Other / general": "long-term health risks of PCOS",
}
DIAGNOSIS_QUERY = "PCOS diagnostic criteria two of three features"
DOMAIN_TAG = {"Metabolic / insulin resistance": "metabolic", "Lifestyle": "lifestyle", "Hyperandrogenism (clinical)": "androgen",
              "Neuroendocrine (LH/FSH axis)": "neuroendocrine", "Ovarian morphology / AMH": "ovarian",
              "Ovulatory / menstrual dysfunction": "ovulatory", "Thyroid / prolactin (differentials)": "differential", "Other / general": "risk"}
DOMAIN_SHORT = {"Metabolic / insulin resistance": "Metabolic", "Lifestyle": "Lifestyle", "Hyperandrogenism (clinical)": "Androgen",
                "Neuroendocrine (LH/FSH axis)": "LH/FSH axis", "Ovarian morphology / AMH": "Ovarian / AMH",
                "Ovulatory / menstrual dysfunction": "Ovulatory", "Thyroid / prolactin (differentials)": "Thyroid / prolactin",
                "Other / general": "Other"}
DOMAIN_PLAIN = {  # patient-facing wording
    "Metabolic / insulin resistance": "How your body handles sugar and weight",
    "Lifestyle": "Diet and activity",
    "Hyperandrogenism (clinical)": "Signs of higher male-type hormones (hair, acne)",
    "Neuroendocrine (LH/FSH axis)": "Brain–ovary hormone signals",
    "Ovarian morphology / AMH": "What the ovaries look like on a scan",
    "Ovulatory / menstrual dysfunction": "Your periods and ovulation",
    "Thyroid / prolactin (differentials)": "Thyroid and prolactin (other causes to rule out)",
    "Other / general": "Other factors",
}

WHY_PLAIN = {  # patient-facing one-liners; each is cited to the passage it paraphrases
    "metabolic": "Many people with PCOS have insulin resistance, where the body needs extra insulin to manage blood sugar, and that extra insulin can push the ovaries to make more male-type hormones.",
    "lifestyle": "Diet and activity affect weight and insulin, and small changes can improve PCOS symptoms.",
    "androgen": "Extra facial or body hair, acne and scalp hair thinning can be signs of higher male-type hormones.",
    "neuroendocrine": "Hormone signals from the brain to the ovaries can be out of balance in PCOS, which affects ovulation.",
    "ovarian": "Ovaries in PCOS often hold many small follicles, which show up on an ultrasound scan or as a high AMH level.",
    "ovulatory": "Irregular periods often mean you are not ovulating regularly, which is one of the main features of PCOS.",
    "differential": "Thyroid problems and high prolactin can cause similar symptoms, so they need to be ruled out.",
    "risk": "PCOS is linked to longer-term health risks, which is why follow-up matters.",
}

NEXT_STEP = {
    "metabolic": "Assess glycaemic status (OGTT preferred, or HbA1c / fasting glucose), lipids and blood pressure.",
    "androgen": "Clinician-scored hirsutism (mFG) and total / free testosterone; testosterone is not in this dataset.",
    "differential": "Exclude mimics: TSH, prolactin and 17-OH-progesterone.",
    "lifestyle": "Structured lifestyle plan: diet quality, 150–300 min/week of activity, modest weight loss if overweight.",
    "ovulatory": "Track cycle lengths; confirm ovulation (luteal progesterone); discuss endometrial protection if cycles are infrequent.",
    "ovarian": "Ovarian morphology by transvaginal ultrasound (follicle number per ovary ≥ 20) or AMH in adults.",
    "neuroendocrine": "Interpret LH/FSH as supportive only; it is not a diagnostic criterion.",
    "risk": "Screen for depression / anxiety and long-term cardiometabolic risk.",
}
NEXT_STEP_PLAIN = {
    "metabolic": "Ask about a blood sugar test (ideally a glucose tolerance test), plus cholesterol and blood pressure checks.",
    "androgen": "Ask about a blood test for testosterone and an examination of hair growth.",
    "differential": "Ask about thyroid and prolactin blood tests, which can cause similar symptoms.",
    "lifestyle": "Small, steady changes to diet and activity (150–300 minutes a week) help most PCOS symptoms.",
    "ovulatory": "Keep a record of your period dates; a doctor may check whether you are ovulating.",
    "ovarian": "A doctor may suggest a pelvic ultrasound or an AMH blood test.",
    "neuroendocrine": "Hormone ratios like LH/FSH are supporting evidence only, not a diagnosis.",
    "risk": "Mood, sleep and long-term heart health are worth discussing too.",
}
MECH_PREF = {"metabolic": ["ir1", "ir3", "ob1"], "lifestyle": ["ls2", "ls1", "ls3"], "androgen": ["ha1", "ha2"], "neuroendocrine": ["ne1", "ne2"],
             "ovarian": ["am1", "dx3", "dx4"], "ovulatory": ["ov1", "dx2"], "differential": ["ex2", "ex1"], "risk": ["rk1"]}
STEP_PREF = {"metabolic": ["ir2", "ob1"], "androgen": ["ha2", "ha1"], "differential": ["ex1", "ex2"], "lifestyle": ["ls1", "ls2"],
             "ovulatory": ["dx2", "ov1"], "ovarian": ["dx3", "am1"], "neuroendocrine": ["ne2", "ne1"], "risk": ["mh1", "rk1"]}
