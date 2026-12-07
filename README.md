# PCOS·AI — Explainable PCOS Risk Screening

**Live demo:** https://pcos-assist.vercel.app

> Research decision support only. Not a diagnostic device.

## Problem

PCOS affects an estimated 8–13% of women of reproductive age, and up to 70% of cases go undiagnosed (WHO). Diagnosis needs two of three Rotterdam criteria, and the tests behind them (labs, ultrasound) are often unavailable at a first visit. Most ML screeners return a bare score that a clinician can't check or explain to a patient.

## Our solution

A web app that turns whatever findings are available into:

- a **calibrated PCOS risk** with the held-out performance of the exact model used
- the **driver domains** behind it (ovulatory, androgen, metabolic, ovarian morphology)
- a **Rotterdam-style proxy**, rule-based clinical flags and **similar past patients**
- a **clinician or patient report** in which every claim is cited to a curated source

## ML architecture

| Stage | What it does |
|---|---|
| Data | Kaggle PCOS dataset (541 women, Kerala, India), cleaned to 48 engineered features |
| Modality tiers | 4 separate models: clinical only, + labs, + ultrasound, full. The app routes to the tier that matches the tests entered |
| Model | ExtraTrees per tier, leakage-safe preprocessing (winsorize, impute, scale) |
| Calibration | Sigmoid (Platt) calibration; threshold chosen for ≥ 90% recall on out-of-fold scores |
| Explainability | SHAP values grouped into clinical driver domains; k-means phenotypes |
| Similar cases | Cosine search over the 432 training patients |

Held-out results (500 trees): full model AUC 0.940, recall 0.861, precision 0.816. Clinical-only model AUC 0.896, recall 0.917. The live demo runs a 150-tree version to fit free hosting; its model card page shows its own numbers.

## RAG report

- **Knowledge base:** 35 curated passages from the 2023 International PCOS Guideline and peer-reviewed reviews
- **Retrieval:** hybrid search — dense (TF-IDF + SVD) and sparse (TF-IDF), fused with Reciprocal Rank Fusion
- **Generation:** a grounded template by default; optionally Claude via the Anthropic API. Any LLM report with fewer than 3 valid citations is replaced by the template
- **Privacy:** nothing a user enters is written to disk

## Stack & deployment

- **Frontend:** Next.js on Vercel (`pcos-ai/frontend`)
- **Backend:** FastAPI + scikit-learn + SHAP on Render (`pcos-ai/backend`)
- Every push to `main` redeploys both

## Run locally

```bash
cd pcos-ai/backend && uv sync && uv run python -m pcos.train && uv run uvicorn app:app --port 8000
cd pcos-ai/frontend && npm install && npm run dev   # http://localhost:3000
```

`PCOS_N_TREES` sets trees per forest (default 500). The original analysis is in `PCOS_AI_RCA_RAG.ipynb`.

## Limitations

Single-region data, no testosterone, and a 109-patient test set, so confidence intervals are wide. Ultrasound tiers partly re-learn the label, since follicle counts are part of the PCOS definition.

## Credits

Team PCOS-AI. Web app built on [Reuben Miranda's pcos-ai](https://github.com/Reubenmiranda/pcos-ai).
