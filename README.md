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

```mermaid
flowchart LR
    A["Patient intake<br/>clinical, labs, ultrasound"] --> B{"Tier router<br/>picks model by tests entered"}
    B --> C["4 tier models<br/>ExtraTrees + sigmoid calibration"]
    C --> D["Calibrated risk<br/>vs recall-90 threshold"]
    C --> E["SHAP<br/>driver domains"]
    A --> F["Rules<br/>Rotterdam proxy, flags"]
    A --> G["Cosine search<br/>similar past patients"]
    D & E & F --> H["Query builder"]
    H --> I["Hybrid retrieval<br/>dense + sparse, RRF"]
    K[("Knowledge base<br/>35 curated passages")] --> I
    I --> J["Report writer<br/>template or Claude"]
    J --> L{"3+ valid citations?"}
    L -- yes --> M["Cited report<br/>clinician or patient"]
    L -- no --> N["Fall back to template"] --> M
```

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

- **Frontend:** Next.js on Vercel
- **Backend:** FastAPI + scikit-learn + SHAP on Render
- Every push to `main` redeploys both

## Run locally

```bash
# terminal 1: API on :8000
cd backend && uv sync && uv run python -m pcos.train && uv run uvicorn app:app --port 8000

# terminal 2: web app on http://localhost:3000
cd frontend && npm install && npm run dev
```

`PCOS_N_TREES` sets trees per forest (default 500). Tests: `cd backend && uv run pytest`.

## Repository structure

```
backend/     FastAPI API, model training and inference (pcos/)
frontend/    Next.js web app
data/raw/    Kaggle PCOS dataset
notebooks/   Original analysis notebook (PCOS_AI_RCA_RAG.ipynb)
```

## Limitations

Single-region data, no testosterone, and a 109-patient test set, so confidence intervals are wide. Ultrasound tiers partly re-learn the label, since follicle counts are part of the PCOS definition.

## Credits

Team PCOS-AI. Web app built on [Reuben Miranda's pcos-ai](https://github.com/Reubenmiranda/pcos-ai).
