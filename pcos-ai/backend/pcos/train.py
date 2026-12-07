"""Train the four tier models and build every artifact the web app needs.

    uv run python -m pcos.train --data ../data/raw/PCOS_data_without_infertility.xlsx

Mirrors the notebook: stratified 80/20 split, ExtraTrees (defaults), sigmoid calibration, a recall-90 threshold chosen on
training out-of-fold scores only, SHAP driver domains, k-means root-cause phenotypes and a patient-case index.
Fully offline: no PubMed fetch, no embedding-model download.
"""
from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import shap
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.cluster import KMeans
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, brier_score_loss, confusion_matrix, f1_score,
                             matthews_corrcoef, precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.preprocessing import normalize as l2norm

from .features import CLINICAL, DOM_LIST, FEATURES, LAB, TIERS, USG, clean, engineer, feature_domain, load_raw, pretty
from .knowledge import HybridRetriever, eval_retrieval, kb_docs
from .preprocess import N_TREES, SEED, build_preprocessor, make_pipe

CV_FOLDS = 5
N_BOOT = 1000
CASE_META_COLS = ["age", "bmi", "cycle_irregular", "foll_max", "amh", "lh_fsh"]


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def choose_threshold(y, p):
    """Screening policy: recall >= 0.90 on training OOF, best precision among those thresholds."""
    ts = np.linspace(0.05, 0.95, 181)
    ok = [t for t in ts if recall_score(y, p >= t) >= 0.90]
    return float(max(ok, key=lambda t: precision_score(y, p >= t, zero_division=0))) if ok else float(ts[0])


def metrics(y, p, t):
    yh = (p >= t).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, yh, labels=[0, 1]).ravel()
    return dict(roc_auc=roc_auc_score(y, p), pr_auc=average_precision_score(y, p), accuracy=accuracy_score(y, yh),
                precision=precision_score(y, yh, zero_division=0), recall=recall_score(y, yh), specificity=tn / max(tn + fp, 1),
                f1=f1_score(y, yh, zero_division=0), mcc=matthews_corrcoef(y, yh), brier=brier_score_loss(y, p),
                tn=int(tn), fp=int(fp), fn=int(fn), tp=int(tp))


def bootstrap_ci(y, p, t, n=N_BOOT):
    rng, out = np.random.default_rng(SEED), []
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        if len(np.unique(y[i])) == 2: out.append(metrics(y[i], p[i], t))
    b = pd.DataFrame(out)
    return b.quantile(0.025).to_dict(), b.quantile(0.975).to_dict()


def shap_matrix(sv):
    if isinstance(sv, list): sv = sv[1] if len(sv) == 2 else sv[0]
    sv = np.asarray(sv)
    return sv[:, :, 1] if sv.ndim == 3 else sv


def domain_vector(c_row, tnames):
    d = defaultdict(float)
    for val, n in zip(c_row, tnames): d[feature_domain(n)] += val
    return np.array([d[k] for k in DOM_LIST])


def subgroup_table(X, y, p, t):
    groups = {"BMI < 25": X["bmi"] < 25, "BMI ≥ 25": X["bmi"] >= 25, "Age < 25": X["age"] < 25,
              "Age 25–35": X["age"].between(25, 35), "Age > 35": X["age"] > 35,
              "Regular cycles": X["cycle_irregular"] == 0, "Irregular cycles": X["cycle_irregular"] == 1}
    rows = []
    for g, m in groups.items():
        m = m.fillna(False).values
        if m.sum() < 5: continue
        yh = p[m] >= t
        rows.append(dict(group=g, n=int(m.sum()), prevalence=float(y[m].mean()),
                         recall=float(recall_score(y[m], yh, zero_division=0)) if y[m].sum() else None,
                         precision=float(precision_score(y[m], yh, zero_division=0)),
                         false_pos_rate=float(((yh == 1) & (y[m] == 0)).sum() / max((y[m] == 0).sum(), 1))))
    return rows


def train_tier(name, feats, Xtr, ytr, Xte, yte, id_tr, skf):
    t0 = time.time()
    pipe = make_pipe(feats)
    oof = cross_val_predict(pipe, Xtr, ytr, cv=skf, method="predict_proba")[:, 1]
    fitted = clone(pipe).fit(Xtr, ytr)  # explanation model (uncalibrated, as in the notebook)
    calibrated = CalibratedClassifierCV(make_pipe(feats), method="sigmoid", cv=skf).fit(Xtr, ytr)
    platt = LogisticRegression(C=1e6, max_iter=1000).fit(_logit(oof).reshape(-1, 1), ytr)
    oof_cal = platt.predict_proba(_logit(oof).reshape(-1, 1))[:, 1]
    thresh = choose_threshold(ytr, oof_cal)
    p_te = calibrated.predict_proba(Xte)[:, 1]
    test = metrics(yte, p_te, thresh)

    pre, est = fitted.named_steps["pre"], fitted.named_steps["model"]
    tnames = list(pre.get_feature_names_out())
    explainer = shap.TreeExplainer(est)
    C_tr = shap_matrix(explainer.shap_values(pre.transform(Xtr)))

    pos = ytr == 1  # root-cause phenotypes: k-means on PCOS patients' positive driver-domain shares
    dv = np.array([np.clip(domain_vector(c, tnames), 0, None) for c in C_tr[pos]])
    dv = dv / np.clip(dv.sum(1, keepdims=True), 1e-9, None)
    km = KMeans(4, n_init=20, random_state=SEED).fit(dv)
    cluster_names = {}
    for k in range(4):
        top2 = np.argsort(-km.cluster_centers_[k])[:2]
        a, b = (DOM_LIST[i].split(" (")[0].split(" /")[0] for i in top2)
        cluster_names[k] = f"{a}-led (+{b.lower()})"
    imp = pd.Series(np.abs(C_tr).mean(0), index=tnames).sort_values(ascending=False)
    dom_imp = imp.groupby([feature_domain(n) for n in imp.index]).sum().sort_values(ascending=False)

    case_pre = build_preprocessor(feats).fit(Xtr)
    case_vecs = l2norm(case_pre.transform(Xtr)).astype("float32")
    I = np.argsort(-(l2norm(case_pre.transform(Xte)).astype("float32") @ case_vecs.T), axis=1)[:, :10]
    case_eval = dict(label_agreement_at_5=float((ytr[I[:, :5]] == yte[:, None]).mean()),
                     knn10_vote_auc=float(roc_auc_score(yte, ytr[I].mean(1))))

    out = dict(name=name, label=TIERS[name][0], features=feats, calibrated=calibrated, fitted=fitted, threshold=thresh,
               tnames=tnames, km=km, cluster_names=cluster_names, case_pre=case_pre, case_vecs=case_vecs,
               case_meta=pd.DataFrame({"patient_id": id_tr, "pcos": ytr}).join(Xtr[CASE_META_COLS].reset_index(drop=True)))
    summary = dict(label=TIERS[name][0], n_features=len(feats), threshold=thresh, cv_auc=float(roc_auc_score(ytr, oof)), test=test,
                   phenotypes={cluster_names[k]: int(n) for k, n in enumerate(np.bincount(km.labels_, minlength=4))},
                   top_features=[dict(feature=pretty(n), importance=float(v)) for n, v in imp.head(12).items()],
                   domain_importance=[dict(domain=d, importance=float(v)) for d, v in dom_imp.items()], case_eval=case_eval)
    print(f"  {name:13s} thr={thresh:.3f} test AUC={test['roc_auc']:.3f} recall={test['recall']:.3f} "
          f"precision={test['precision']:.3f} ({time.time() - t0:.0f}s)")
    return out, summary, p_te


def main(data_path: str, out_dir: str):
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    df, clean_log = clean(load_raw(data_path))
    df = engineer(df)
    print(f"clean data {df.shape}, PCOS prevalence {df.pcos.mean():.3f}")
    X, y, ids = df[FEATURES], df["pcos"].values, df["patient_id"].values
    Xtr, Xte, ytr, yte, id_tr, id_te = train_test_split(X, y, ids, test_size=0.2, stratify=y, random_state=SEED)
    Xtr, Xte = Xtr.reset_index(drop=True), Xte.reset_index(drop=True)
    skf = StratifiedKFold(CV_FOLDS, shuffle=True, random_state=SEED)

    non_pcos_amh = Xtr.loc[ytr == 0, "amh"].dropna()
    amh_high = float(non_pcos_amh.quantile(0.90))

    tiers, summaries, p_full = {}, {}, None
    for name, (_, feats) in TIERS.items():
        tiers[name], summaries[name], p_te = train_tier(name, feats, Xtr, ytr, Xte, yte, id_tr, skf)
        if name == "full": p_full = p_te
    full_thr = tiers["full"]["threshold"]
    lo, hi = bootstrap_ci(yte, p_full, full_thr)

    docs = kb_docs()
    retriever = HybridRetriever(docs)
    retrieval_eval = {m: eval_retrieval(retriever, m) for m in ("sparse", "dense", "hybrid")}

    joblib.dump(dict(tiers=tiers, amh_high=amh_high, retriever=retriever), out / "models.joblib", compress=3)

    # demo examples from the held-out test set (public Kaggle data): most confident positive, a borderline case, a clear negative
    order = np.argsort(-p_full)
    picks = {"Classic presentation": int(order[0]), "Borderline": int(np.argsort(np.abs(p_full - full_thr))[0]),
             "Low risk": int(order[-1])}
    examples = []
    raw_cols = ["age", "height_cm", "weight_kg", "waist_in", "hip_in", "cycle_irregular", "cycle_length", "weight_gain", "hair_growth",
                "skin_darkening", "hair_loss", "pimples", "fast_food", "reg_exercise", "pulse_bpm", "rr", "bp_sys", "bp_dia",
                "marriage_yrs", "pregnant", "abortions", "blood_group", "fsh", "lh", "amh", "tsh", "prl", "prg", "vitd3", "rbs", "hb",
                "beta_hcg_1", "beta_hcg_2", "foll_l", "foll_r", "fsize_l", "fsize_r", "endometrium"]
    for label, i in picks.items():
        r = Xte.iloc[i]
        vals = {}
        for c in raw_cols:
            v = r.get(c)
            if v is None or pd.isna(v): continue
            if c in ("waist_in", "hip_in"): vals[c.replace("_in", "_cm")] = round(float(v) * 2.54, 1)
            else: vals[c] = round(float(v), 2)
        examples.append(dict(label=label, patient_id=str(id_te[i]), true_label=int(yte[i]), inputs=vals))

    card = dict(
        built_at=time.strftime("%Y-%m-%d %H:%M"), dataset=dict(rows=int(len(df)), prevalence=float(df.pcos.mean()),
                                                                 train=int(len(ytr)), test=int(len(yte)), source="Kaggle PCOS (Kottarathil), 10 hospitals in Kerala, India"),
        feature_counts=dict(clinical=len(CLINICAL), lab=len(LAB), ultrasound=len(USG), total=len(FEATURES)),
        cleaning_log=clean_log, tiers=summaries, full_ci=dict(low=lo, high=hi),
        subgroups=subgroup_table(Xte, yte, p_full, full_thr), retrieval=retrieval_eval, kb_passages=len(docs),
        amh_high=amh_high, model=f"ExtraTrees ({N_TREES} trees, library defaults) + sigmoid calibration",
        threshold_policy="Recall ≥ 0.90 on training out-of-fold scores, best precision",
    )
    (out / "model_card.json").write_text(json.dumps(card, indent=2, default=float))
    (out / "examples.json").write_text(json.dumps(examples, indent=2))
    print("hybrid retrieval:", {k: round(v, 3) for k, v in retrieval_eval["hybrid"].items()})
    print("artifacts ->", out.resolve())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(Path(__file__).resolve().parents[2] / "data/raw/PCOS_data_without_infertility.xlsx"))
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "artifacts"))
    a = ap.parse_args()
    main(a.data, a.out)
