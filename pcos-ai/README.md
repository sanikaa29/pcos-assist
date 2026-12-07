# PCOS·AI web app

An explainable PCOS risk screen built on the team notebook (`PCOS_AI_RCA_RAG.ipynb`). It gives you a calibrated risk, the driver domains behind it, a Rotterdam-style proxy, rule-based flags, similar past patients and a report where every claim is cited.

Research decision support only. Not a diagnostic device.

## Run it

```bash
# 1. Backend: train once (~30 s), then serve
cd backend
uv sync
uv run python -m pcos.train        # writes artifacts/ from data/raw/PCOS_data_without_infertility.xlsx
uv run uvicorn app:app --port 8000

# 2. Frontend, in a second terminal
cd frontend
npm install
npm run dev                         # http://localhost:3000
```

Tests: `cd backend && uv run pytest`.

## How it maps to the notebook

| Notebook | App |
|---|---|
| Cleaning, feature engineering (48 features) | `backend/pcos/features.py` |
| ExtraTrees (tuned = defaults), sigmoid calibration, recall-90 threshold | `backend/pcos/preprocess.py`, `train.py` |
| Modality tiers (clinical, +lab, +ultrasound, full) | Four separate models; the app routes to the tier that matches the tests entered |
| SHAP driver domains, k-means phenotypes, flags, Rotterdam proxy | `train.py`, `engine.py`, `rules.py` |
| FAISS patient-case index | Cosine search over the 432 training patients (numpy, same maths) |
| Knowledge DB + hybrid RAG | 35 curated passages; TF-IDF+SVD dense plus TF-IDF sparse, fused with RRF |
| Qwen report + template fallback | `backend/pcos/report.py` (see below) |

Held-out results reproduce the notebook. The full model scores AUC 0.940, recall 0.861 and precision 0.816. The clinical-only model scores AUC 0.896 and recall 0.917. The model card page (`/model`) shows the full table.

## Offline by design

- No PubMed fetch and no embedding-model download.
- The report uses the grounded template by default.
- To try an LLM writer, set it before starting the API:
  - `PCOS_REPORT_BACKEND=agent-sdk` uses your local Claude Code login through the Claude Agent SDK. This is for local use only. Anthropic does not allow a claude.ai login to serve other people.
  - `PCOS_REPORT_BACKEND=api` uses `ANTHROPIC_API_KEY`. Use this one if the app is hosted for others.
  - An LLM report with fewer than 3 valid citations is replaced by the template.
- Nothing a user enters is written to disk. Assessments live in memory only, capped at 200.

## Known limits

- The data is 541 women from one region, with no testosterone. The test set has only 109 patients, so the confidence intervals are wide.
- Follicle counts are part of the PCOS definition, so the ultrasound tiers partly re-learn the label.
- Not in v1: follow-up chat, accounts, saved history.
