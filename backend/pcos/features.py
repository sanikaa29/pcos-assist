"""Cleaning, feature engineering, feature groups and intake schema (ported from the PCOS-AI notebook)."""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

CANON = {  # normalised raw header -> clean name
    "slno": "sl_no", "patientfileno": "patient_id", "pcosyn": "pcos", "ageyrs": "age", "weightkg": "weight_kg",
    "heightcm": "height_cm", "bmi": "bmi", "bloodgroup": "blood_group", "pulseratebpm": "pulse_bpm", "rrbreathsmin": "rr",
    "hbgdl": "hb", "cycleri": "cycle_ri", "cyclelengthdays": "cycle_length", "marraigestatusyrs": "marriage_yrs",
    "marriagestatusyrs": "marriage_yrs", "pregnantyn": "pregnant", "noofabortions": "abortions", "noofaborptions": "abortions",
    "ibetahcgmiuml": "beta_hcg_1", "iibetahcgmiuml": "beta_hcg_2", "fshmiuml": "fsh", "lhmiuml": "lh",
    "fshlh": "fsh_lh_orig", "hipinch": "hip_in", "waistinch": "waist_in", "waisthipratio": "whr_orig",
    "tshmiul": "tsh", "amhngml": "amh", "prlngml": "prl", "vitd3ngml": "vitd3", "prgngml": "prg", "rbsmgdl": "rbs",
    "weightgainyn": "weight_gain", "hairgrowthyn": "hair_growth", "skindarkeningyn": "skin_darkening",
    "hairlossyn": "hair_loss", "pimplesyn": "pimples", "fastfoodyn": "fast_food", "regexerciseyn": "reg_exercise",
    "bpsystolicmmhg": "bp_sys", "bpdiastolicmmhg": "bp_dia", "folliclenol": "foll_l", "folliclenor": "foll_r",
    "avgfsizelmm": "fsize_l", "avgfsizermm": "fsize_r", "endometriummm": "endometrium"}

BINARY_RAW = ["pregnant", "weight_gain", "hair_growth", "skin_darkening", "hair_loss", "pimples", "fast_food", "reg_exercise"]
BOUNDS = {  # physiologically plausible ranges; values outside become NaN (then imputed in-fold)
    "age": (12, 60), "weight_kg": (25, 200), "height_cm": (120, 200), "pulse_bpm": (40, 150), "rr": (8, 40), "hb": (5, 20),
    "cycle_length": (0, 15), "marriage_yrs": (0, 45), "abortions": (0, 10), "beta_hcg_1": (0, 2e5), "beta_hcg_2": (0, 2e5),
    "fsh": (0, 100), "lh": (0, 100), "hip_in": (20, 70), "waist_in": (18, 65), "tsh": (0, 100), "amh": (0, 70), "prl": (0, 300),
    "vitd3": (0, 150), "prg": (0, 100), "rbs": (40, 500), "bp_sys": (70, 200), "bp_dia": (40, 130), "foll_l": (0, 40),
    "foll_r": (0, 40), "fsize_l": (0, 30), "fsize_r": (0, 30), "endometrium": (0, 25)}
BLOOD = {11: "A+", 12: "A-", 13: "B+", 14: "B-", 15: "O+", 16: "O-", 17: "AB+", 18: "AB-"}


def norm_key(c) -> str:
    return re.sub(r"[^a-z0-9]", "", str(c).lower())


def load_raw(path: str) -> pd.DataFrame:
    if path.lower().endswith((".xlsx", ".xls")):
        xls = pd.ExcelFile(path)
        sheet = "Full_new" if "Full_new" in xls.sheet_names else xls.sheet_names[0]
        return pd.read_excel(path, sheet_name=sheet)
    return pd.read_csv(path)


def clean(df_raw: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    log: list[str] = []
    df = df_raw.copy()
    ren, drop = {}, []
    for c in df.columns:
        k = norm_key(c)
        if k.startswith("unnamed"):
            drop.append(c); log.append(f"dropped empty column '{c}' ({df[c].notna().sum()} non-null)")
        elif k in CANON:
            ren[c] = CANON[k]
        else:
            ren[c] = re.sub(r"[^a-z0-9]+", "_", str(c).lower()).strip("_"); log.append(f"unrecognised column '{c}' kept as {ren[c]}")
    df = df.drop(columns=drop).rename(columns=ren)
    for c in df.columns:  # numbers stored as text ("1.99.", "a")
        if not pd.api.types.is_numeric_dtype(df[c]):
            s = df[c].astype(str).str.strip().str.replace(",", "", regex=False).str.replace(r"\.+$", "", regex=True)
            s = s.replace({"": np.nan, "nan": np.nan, "None": np.nan})
            num = pd.to_numeric(s, errors="coerce")
            bad = num.isna() & s.notna()
            if bad.any(): log.append(f"{c}: {int(bad.sum())} non-numeric value(s) {list(s[bad].unique()[:3])} -> NaN")
            fixed = int((num.notna() & pd.to_numeric(df[c], errors="coerce").isna()).sum())
            if fixed: log.append(f"{c}: repaired {fixed} malformed number(s)")
            df[c] = num
    df = df[df["pcos"].isin([0, 1])].copy(); df["pcos"] = df["pcos"].astype(int)
    key_cols = [c for c in df.columns if c != "sl_no"]
    nd = int(df.duplicated(subset=key_cols).sum())
    if nd: log.append(f"removed {nd} exact duplicate row(s)")
    df = df.drop_duplicates(subset=key_cols)
    if "patient_id" in df:
        pid = df["patient_id"].map(lambda v: str(int(v)) if isinstance(v, (int, float, np.integer, np.floating)) and pd.notna(v)
                                    and float(v).is_integer() else str(v))
        df["patient_id"] = pid + pd.Series(np.where(pid.duplicated(), "_dup", ""), index=df.index)
    else:
        df["patient_id"] = [f"P{i:04d}" for i in range(len(df))]
    for c in [c for c in BINARY_RAW if c in df]:
        bad = ~df[c].isin([0, 1]) & df[c].notna()
        if bad.any(): log.append(f"{c}: {int(bad.sum())} value(s) not 0/1 -> NaN")
        df.loc[bad, c] = np.nan
    if "cycle_ri" in df:  # 2 = regular, 4 = irregular; stray 5 treated as irregular
        n5 = int((df["cycle_ri"] == 5).sum())
        if n5: log.append(f"cycle_ri: {n5} row(s) with undefined code 5 -> treated as irregular")
        df["cycle_irregular"] = df["cycle_ri"].map({2: 0, 4: 1, 5: 1})
        df = df.drop(columns="cycle_ri")
    if "height_cm" in df:
        m = df["height_cm"].between(1.2, 2.1)
        if m.any(): log.append(f"height_cm: {int(m.sum())} value(s) in metres -> x100"); df.loc[m, "height_cm"] *= 100
    for c, (lo, hi) in BOUNDS.items():
        if c in df:
            out = df[c].notna() & ~df[c].between(lo, hi)
            if out.any(): log.append(f"{c}: {int(out.sum())} implausible value(s) {sorted(df.loc[out, c].round(2).unique())[:4]} -> NaN")
            df.loc[out, c] = np.nan
    df = add_derived(df, log)
    df = df.drop(columns=[c for c in ("fsh_lh_orig", "whr_orig", "sl_no") if c in df])
    if "blood_group" in df: df.loc[~df["blood_group"].isin(list(BLOOD)), "blood_group"] = np.nan
    return df.reset_index(drop=True), log


def add_derived(df: pd.DataFrame, log: list[str] | None = None) -> pd.DataFrame:
    """BMI, waist:hip and LH/FSH recomputed from their parts (used for training rows and for new patients)."""
    if {"weight_kg", "height_cm"} <= set(df):
        bmi_new = df["weight_kg"] / (df["height_cm"] / 100) ** 2
        if log is not None and "bmi" in df:
            off = (df["bmi"] - bmi_new).abs() > 1
            if off.any(): log.append(f"bmi: {int(off.sum())} value(s) inconsistent with weight/height -> recomputed")
        df["bmi"] = bmi_new.where(bmi_new.between(10, 70))
    if {"waist_in", "hip_in"} <= set(df): df["whr"] = df["waist_in"] / df["hip_in"]
    if {"lh", "fsh"} <= set(df): df["lh_fsh"] = df["lh"] / df["fsh"].where(df["fsh"] > 0)
    return df


def engineer(d: pd.DataFrame) -> pd.DataFrame:
    d = d.copy()
    if {"waist_in", "height_cm"} <= set(d): d["whtr"] = d["waist_in"] * 2.54 / d["height_cm"]
    if {"foll_l", "foll_r"} <= set(d):
        d["foll_total"] = d["foll_l"] + d["foll_r"]
        d["foll_max"] = d[["foll_l", "foll_r"]].max(axis=1)
        d["foll_asym"] = (d["foll_l"] - d["foll_r"]).abs()
    if {"fsize_l", "fsize_r"} <= set(d): d["fsize_mean"] = d[["fsize_l", "fsize_r"]].mean(axis=1)
    ha = [c for c in ("hair_growth", "pimples", "hair_loss") if c in d]
    d["ha_score"] = d[ha].sum(axis=1, min_count=1)
    if {"fast_food", "reg_exercise"} <= set(d): d["lifestyle_risk"] = d["fast_food"] + (1 - d["reg_exercise"])
    return d


CLINICAL = ["age", "weight_kg", "height_cm", "bmi", "waist_in", "hip_in", "whr", "whtr", "pulse_bpm", "rr", "bp_sys", "bp_dia",
            "cycle_irregular", "cycle_length", "marriage_yrs", "pregnant", "abortions", "blood_group", "weight_gain",
            "hair_growth", "skin_darkening", "hair_loss", "pimples", "fast_food", "reg_exercise", "ha_score", "lifestyle_risk"]
LAB = ["hb", "fsh", "lh", "lh_fsh", "tsh", "amh", "prl", "vitd3", "prg", "rbs", "beta_hcg_1", "beta_hcg_2"]
USG = ["foll_l", "foll_r", "foll_total", "foll_max", "foll_asym", "fsize_l", "fsize_r", "fsize_mean", "endometrium"]
FEATURES = CLINICAL + LAB + USG
BINARY = ["cycle_irregular"] + BINARY_RAW
CATEG = ["blood_group"]
SKEWED = ["fsh", "lh", "lh_fsh", "amh", "prl", "tsh", "vitd3", "prg", "rbs", "beta_hcg_1", "beta_hcg_2"]

TIERS = {  # name -> (label, features); routed by which test groups the user filled in
    "clinical": ("Clinical only", CLINICAL),
    "clinical_lab": ("Clinical + labs", CLINICAL + LAB),
    "clinical_usg": ("Clinical + ultrasound", CLINICAL + USG),
    "full": ("Clinical + labs + ultrasound", FEATURES),
}

DOMAINS = {
    "Metabolic / insulin resistance": ["bmi", "weight_kg", "waist_in", "hip_in", "whr", "whtr", "rbs", "weight_gain", "skin_darkening"],
    "Lifestyle": ["fast_food", "reg_exercise", "lifestyle_risk"],
    "Hyperandrogenism (clinical)": ["hair_growth", "pimples", "hair_loss", "ha_score"],
    "Neuroendocrine (LH/FSH axis)": ["lh", "fsh", "lh_fsh"],
    "Ovarian morphology / AMH": ["foll_l", "foll_r", "foll_total", "foll_max", "foll_asym", "fsize_l", "fsize_r", "fsize_mean", "amh"],
    "Ovulatory / menstrual dysfunction": ["cycle_irregular", "cycle_length", "prg", "endometrium"],
    "Thyroid / prolactin (differentials)": ["tsh", "prl"],
}
DOMAIN_OF = {f: d for d, fs in DOMAINS.items() for f in fs}
DOM_LIST = list(DOMAINS) + ["Other / general"]

PRETTY = {"foll_l": "Follicles (left)", "foll_r": "Follicles (right)", "foll_total": "Follicles (total)", "foll_max": "Follicles (max ovary)",
          "foll_asym": "Follicle asymmetry", "fsize_l": "Avg follicle size L (mm)", "fsize_r": "Avg follicle size R (mm)",
          "fsize_mean": "Avg follicle size (mm)", "amh": "AMH (ng/mL)", "lh": "LH (mIU/mL)", "fsh": "FSH (mIU/mL)", "lh_fsh": "LH/FSH ratio",
          "bmi": "BMI", "whr": "Waist:hip ratio", "whtr": "Waist:height ratio", "rbs": "Random glucose (mg/dL)", "weight_gain": "Weight gain",
          "skin_darkening": "Skin darkening", "hair_growth": "Excess hair growth", "pimples": "Acne", "hair_loss": "Hair loss",
          "ha_score": "Androgenic symptom count", "cycle_irregular": "Irregular cycles", "cycle_length": "Period length (days)",
          "prg": "Progesterone (ng/mL)", "endometrium": "Endometrium (mm)", "tsh": "TSH (mIU/L)", "prl": "Prolactin (ng/mL)",
          "fast_food": "Fast food", "reg_exercise": "Regular exercise", "lifestyle_risk": "Lifestyle risk score",
          "vitd3": "Vitamin D3 (ng/mL)", "weight_kg": "Weight (kg)", "waist_in": "Waist (in)", "hip_in": "Hip (in)", "age": "Age",
          "marriage_yrs": "Years married", "height_cm": "Height (cm)", "pulse_bpm": "Pulse (bpm)", "rr": "Respiratory rate",
          "bp_sys": "Systolic BP", "bp_dia": "Diastolic BP", "pregnant": "Currently pregnant", "abortions": "Pregnancy losses",
          "hb": "Haemoglobin (g/dL)", "beta_hcg_1": "β-HCG I (mIU/mL)", "beta_hcg_2": "β-HCG II (mIU/mL)", "blood_group": "Blood group"}


def feature_domain(tname: str) -> str:
    base = tname.replace("missingindicator_", "")
    if base.startswith("blood_group"): return "Other / general"
    return DOMAIN_OF.get(base, "Other / general")


def pretty(t: str) -> str:
    base = t.replace("missingindicator_", "")
    if base.startswith("blood_group_"):
        try: return f"Blood group {BLOOD[int(float(base.split('_')[-1]))]}"
        except (ValueError, KeyError): return "Blood group"
    p = PRETTY.get(base, base)
    return f"{p} [missing]" if t.startswith("missingindicator_") else p


# ---------------------------------------------------------------- intake schema
# What the web form asks for. Waist and hip are taken in cm and converted to the dataset's inches.
def _num(name, label, unit, group, tier, lo, hi, step=1, hint=None, required=False):
    return dict(name=name, label=label, unit=unit, kind="number", group=group, tier=tier, min=lo, max=hi, step=step,
                hint=hint, required=required)


def _bool(name, label, group, hint=None):
    return dict(name=name, label=label, kind="bool", group=group, tier="clinical", hint=hint)


INTAKE_FIELDS = [
    _num("age", "Age", "years", "body", "clinical", 12, 60, required=True),
    _num("height_cm", "Height", "cm", "body", "clinical", 120, 200, 0.5, required=True),
    _num("weight_kg", "Weight", "kg", "body", "clinical", 25, 200, 0.1, required=True),
    _num("waist_cm", "Waist", "cm", "body", "clinical", 45, 165, 0.5, "At the narrowest point, or midway between rib and hip bone"),
    _num("hip_cm", "Hip", "cm", "body", "clinical", 50, 178, 0.5, "At the widest point"),
    dict(name="cycle_irregular", label="Menstrual cycle", kind="choice", group="cycle", tier="clinical", required=True,
         options=[{"value": 0, "label": "Regular"}, {"value": 1, "label": "Irregular"}],
         hint="Irregular: cycles under 21 or over 35 days, or fewer than 8 a year"),
    _num("cycle_length", "Period length", "days of bleeding", "cycle", "clinical", 0, 15),
    _bool("weight_gain", "Recent weight gain", "symptoms"),
    _bool("hair_growth", "Excess hair growth (face, chest, abdomen)", "symptoms"),
    _bool("skin_darkening", "Skin darkening (neck, armpits, groin)", "symptoms", "Possible acanthosis nigricans"),
    _bool("hair_loss", "Scalp hair thinning", "symptoms"),
    _bool("pimples", "Persistent acne", "symptoms"),
    _bool("fast_food", "Eats fast food regularly", "lifestyle"),
    _bool("reg_exercise", "Exercises regularly", "lifestyle"),
    _num("pulse_bpm", "Pulse", "bpm", "vitals", "clinical", 40, 150),
    _num("rr", "Respiratory rate", "breaths/min", "vitals", "clinical", 8, 40),
    _num("bp_sys", "Systolic BP", "mmHg", "vitals", "clinical", 70, 200),
    _num("bp_dia", "Diastolic BP", "mmHg", "vitals", "clinical", 40, 130),
    _num("marriage_yrs", "Years married", "years", "history", "clinical", 0, 45),
    _bool("pregnant", "Currently pregnant", "history"),
    _num("abortions", "Pregnancy losses", "count", "history", "clinical", 0, 10),
    dict(name="blood_group", label="Blood group", kind="choice", group="history", tier="clinical",
         options=[{"value": k, "label": v} for k, v in BLOOD.items()]),
    _num("fsh", "FSH", "mIU/mL", "hormones", "lab", 0, 100, 0.01),
    _num("lh", "LH", "mIU/mL", "hormones", "lab", 0, 100, 0.01),
    _num("amh", "AMH", "ng/mL", "hormones", "lab", 0, 70, 0.01, "Anti-Müllerian hormone"),
    _num("tsh", "TSH", "mIU/L", "hormones", "lab", 0, 100, 0.01),
    _num("prl", "Prolactin", "ng/mL", "hormones", "lab", 0, 300, 0.01),
    _num("prg", "Progesterone", "ng/mL", "hormones", "lab", 0, 100, 0.01),
    _num("vitd3", "Vitamin D3", "ng/mL", "other_labs", "lab", 0, 150, 0.1),
    _num("rbs", "Random glucose", "mg/dL", "other_labs", "lab", 40, 500),
    _num("hb", "Haemoglobin", "g/dL", "other_labs", "lab", 5, 20, 0.1),
    _num("beta_hcg_1", "β-HCG (I)", "mIU/mL", "other_labs", "lab", 0, 200000, 0.01),
    _num("beta_hcg_2", "β-HCG (II)", "mIU/mL", "other_labs", "lab", 0, 200000, 0.01),
    _num("foll_l", "Follicles, left ovary", "count", "ultrasound", "usg", 0, 40),
    _num("foll_r", "Follicles, right ovary", "count", "ultrasound", "usg", 0, 40),
    _num("fsize_l", "Avg follicle size, left", "mm", "ultrasound", "usg", 0, 30, 0.1),
    _num("fsize_r", "Avg follicle size, right", "mm", "ultrasound", "usg", 0, 30, 0.1),
    _num("endometrium", "Endometrium thickness", "mm", "ultrasound", "usg", 0, 25, 0.1),
]
FIELD_BY_NAME = {f["name"]: f for f in INTAKE_FIELDS}
LAB_INPUTS = [f["name"] for f in INTAKE_FIELDS if f["tier"] == "lab"]
USG_INPUTS = [f["name"] for f in INTAKE_FIELDS if f["tier"] == "usg"]
