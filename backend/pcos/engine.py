"""Inference: one patient's intake -> risk, drivers, flags, Rotterdam proxy, phenotype, similar cases and retrieved sources."""
from __future__ import annotations

import json
import math
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import shap
from sklearn.preprocessing import normalize as l2norm

from .features import (BINARY, BOUNDS, DOM_LIST, FEATURES, FIELD_BY_NAME, INTAKE_FIELDS, LAB_INPUTS, TIERS, USG_INPUTS, add_derived,
                       engineer, feature_domain, pretty)
from .rules import (BAND_LABEL, DIAGNOSIS_QUERY, DOMAIN_PLAIN, DOMAIN_QUERY, DOMAIN_SHORT, DOMAIN_TAG, band, clinical_flags,
                    rotterdam_proxy)
from .train import CASE_META_COLS, domain_vector, shap_matrix

ARTIFACTS = Path(__file__).resolve().parents[1] / "artifacts"
K_CTX = 9


def _clean(v):
    """JSON-safe scalar."""
    if v is None: return None
    if isinstance(v, (np.integer,)): return int(v)
    if isinstance(v, (float, np.floating)):
        return None if math.isnan(v) else round(float(v), 3)
    return v


def _display(key: str, v):
    """Human-readable value for a feature (yes/no for binary inputs, trimmed numbers otherwise)."""
    v = _clean(v)
    if v is None: return "not provided"
    if key == "cycle_irregular": return "irregular" if v == 1 else "regular"
    if key in BINARY: return "yes" if v == 1 else "no"
    if key.startswith("blood_group"): return "yes" if v == 1 else "no"
    if isinstance(v, float):
        if v.is_integer(): return int(v)
        return round(v, 2) if abs(v) < 10 else round(v, 1)
    return v


class InputError(ValueError):
    pass


class Engine:
    def __init__(self, artifacts: Path = ARTIFACTS):
        bundle = joblib.load(artifacts / "models.joblib")
        self.tiers = bundle["tiers"]
        self.amh_high = bundle["amh_high"]
        self.retriever = bundle["retriever"]
        self.card = json.loads((artifacts / "model_card.json").read_text())
        self.examples = json.loads((artifacts / "examples.json").read_text())
        self._explainers: dict = {}

    # ------------------------------------------------------------------ inputs
    def parse_inputs(self, raw: dict) -> tuple[dict, list[str]]:
        """Validate the form payload. Unknown keys are rejected; out-of-range values are dropped with a warning."""
        vals, warnings = {}, []
        for k, v in raw.items():
            if v is None or v == "": continue
            spec = FIELD_BY_NAME.get(k)
            if spec is None: raise InputError(f"unknown field '{k}'")
            try: x = float(v)
            except (TypeError, ValueError): raise InputError(f"'{spec['label']}' must be a number")
            if spec["kind"] == "bool" and x not in (0, 1): raise InputError(f"'{spec['label']}' must be yes or no")
            if spec["kind"] == "choice" and x not in {o["value"] for o in spec["options"]}:
                raise InputError(f"'{spec['label']}' has an invalid option")
            if spec["kind"] == "number" and not (spec["min"] <= x <= spec["max"]):
                warnings.append(f"{spec['label']} {x:g} {spec['unit']} is outside the plausible range "
                                f"({spec['min']:g}–{spec['max']:g}); it was ignored.")
                continue
            vals[k] = x
        for f in INTAKE_FIELDS:
            if f.get("required") and f["name"] not in vals:
                raise InputError(f"'{f['label']}' is required")
        return vals, warnings

    @staticmethod
    def to_feature_row(vals: dict) -> pd.DataFrame:
        row = {k: v for k, v in vals.items() if k not in ("waist_cm", "hip_cm")}
        if "waist_cm" in vals: row["waist_in"] = vals["waist_cm"] / 2.54
        if "hip_cm" in vals: row["hip_in"] = vals["hip_cm"] / 2.54
        df = pd.DataFrame([row], dtype=float)
        for c, (lo, hi) in BOUNDS.items():
            if c in df and not df[c].between(lo, hi).all(): df[c] = np.nan
        df = engineer(add_derived(df))
        for c in FEATURES:
            if c not in df: df[c] = np.nan
        return df[FEATURES].reset_index(drop=True)

    @staticmethod
    def pick_tier(vals: dict) -> str:
        has_lab = any(k in vals for k in LAB_INPUTS)
        has_usg = any(k in vals for k in USG_INPUTS)
        return {(False, False): "clinical", (True, False): "clinical_lab", (False, True): "clinical_usg", (True, True): "full"}[(has_lab, has_usg)]

    def _explainer(self, tier: str):
        if tier not in self._explainers:
            self._explainers[tier] = shap.TreeExplainer(self.tiers[tier]["fitted"].named_steps["model"])
        return self._explainers[tier]

    # ------------------------------------------------------------------ assess
    def assess(self, raw: dict) -> dict:
        vals, warnings = self.parse_inputs(raw)
        tier = self.pick_tier(vals)
        T = self.tiers[tier]
        X = self.to_feature_row(vals)
        Xq = X[T["features"]]
        row = X.iloc[0].to_dict()

        p = float(T["calibrated"].predict_proba(Xq)[0, 1])
        thr = float(T["threshold"])
        pre = T["fitted"].named_steps["pre"]
        c = shap_matrix(self._explainer(tier).shap_values(pre.transform(Xq)))[0]
        tnames = T["tnames"]

        dv = domain_vector(c, tnames)
        pos = np.clip(dv, 0, None)
        share = pos / pos.sum() if pos.sum() > 0 else pos
        drivers = sorted([dict(domain=k, short=DOMAIN_SHORT[k], plain=DOMAIN_PLAIN[k], contribution=float(dv[i]), share=float(share[i]))
                          for i, k in enumerate(DOM_LIST)], key=lambda d: -d["contribution"])
        key = [d for d in drivers if d["contribution"] > 0 and d["share"] >= 0.05 and d["domain"] != "Other / general"][:3]

        feats = []
        for j in np.argsort(-np.abs(c))[:10]:
            name = tnames[j]
            if abs(c[j]) < 1e-4: break
            base = name.replace("missingindicator_", "")
            value = "not provided" if name.startswith("missingindicator_") else _display(base, row.get(base))
            feats.append(dict(feature=pretty(name), key=base, value=value, domain=feature_domain(name),
                              contribution=round(float(c[j]), 4), provided=base in vals or base in _derived_from(vals)))

        phenotype = None
        if p >= thr:
            phenotype = T["cluster_names"][int(T["km"].predict((pos / max(pos.sum(), 1e-9)).reshape(1, -1))[0])]

        sims = (T["case_vecs"] @ l2norm(T["case_pre"].transform(Xq)).astype("float32")[0])
        top = np.argsort(-sims)[:5]
        meta = T["case_meta"].iloc[top]
        similar = [dict(patient_id=str(m.patient_id), similarity=round(float(s), 3), pcos=int(m.pcos),
                        **{k: _clean(getattr(m, k)) for k in CASE_META_COLS}) for (_, m), s in zip(meta.iterrows(), sims[top])]

        ctx, seen = [], set()
        queries = [(DOMAIN_QUERY[d["domain"]], 2) for d in key] + [(DIAGNOSIS_QUERY, 1), (DOMAIN_QUERY["Thyroid / prolactin (differentials)"], 1),
                                                                    (DOMAIN_QUERY["Metabolic / insulin resistance"], 1), (DOMAIN_QUERY["Lifestyle"], 1)]
        for q, kq in queries:
            got = 0
            for d in self.retriever.search(q, k=6):
                if got >= kq or len(ctx) >= K_CTX: break
                if d["id"] not in seen: ctx.append(d); seen.add(d["id"]); got += 1

        tier_feats = T["features"]
        imputed = [pretty(f) for f in tier_feats if pd.isna(row.get(f))]
        b = band(p, thr)
        return dict(
            tier=tier, tier_label=T["label"], tier_performance=self.card["tiers"][tier]["test"],
            probability=round(p, 4), threshold=round(thr, 4), band=b, band_label=BAND_LABEL[b], screen_positive=p >= thr,
            drivers=drivers, key_drivers=key, top_features=feats, flags=clinical_flags(row, self.amh_high),
            rotterdam=rotterdam_proxy(row, self.amh_high), phenotype=phenotype,
            similar_cases=similar, similar_pcos=int(sum(s["pcos"] for s in similar)),
            sources=[{k: d[k] for k in ("id", "tag", "title", "text", "citation", "url")} for d in ctx],
            derived={k: _clean(row.get(k)) for k in ("bmi", "whr", "whtr", "lh_fsh", "foll_total", "foll_max", "ha_score")},
            imputed=imputed, n_tier_features=len(tier_feats), warnings=warnings,
            retrieval_tags=[DOMAIN_TAG[d["domain"]] for d in key],
        )


def _derived_from(vals: dict) -> set[str]:
    out = set()
    if {"weight_kg", "height_cm"} <= set(vals): out.add("bmi")
    if {"waist_cm", "hip_cm"} <= set(vals): out |= {"whr", "waist_in", "hip_in"}
    if "waist_cm" in vals:
        out.add("waist_in")
        if "height_cm" in vals: out.add("whtr")
    if "hip_cm" in vals: out.add("hip_in")
    if {"lh", "fsh"} <= set(vals): out.add("lh_fsh")
    if {"foll_l", "foll_r"} <= set(vals): out |= {"foll_total", "foll_max", "foll_asym"}
    if {"fsize_l", "fsize_r"} <= set(vals): out.add("fsize_mean")
    if any(k in vals for k in ("hair_growth", "pimples", "hair_loss")): out.add("ha_score")
    if {"fast_food", "reg_exercise"} <= set(vals): out.add("lifestyle_risk")
    return out
