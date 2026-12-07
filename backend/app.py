"""PCOS-AI web API.

    uv run uvicorn app:app --port 8000
"""
from __future__ import annotations

import json
import uuid
from collections import OrderedDict

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from pcos.engine import Engine, InputError
from pcos.features import INTAKE_FIELDS
from pcos.report import AUDIENCES, backend_name, stream_report

app = FastAPI(title="PCOS-AI")
import os
ORIGINS = ["http://localhost:3000", "http://127.0.0.1:3000"] + [o.strip().rstrip("/") for o in os.getenv("FRONTEND_URL", "").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["*"], allow_headers=["*"])
ENGINE = Engine()
MAX_CACHED = 200
ASSESSMENTS: OrderedDict[str, dict] = OrderedDict()  # in-memory only; nothing is written to disk


class AssessRequest(BaseModel):
    inputs: dict[str, float | int | str | None]


@app.get("/api/health")
def health():
    return {"ok": True, "report_backend": backend_name()}


@app.get("/api/schema")
def schema():
    return {"fields": INTAKE_FIELDS, "examples": ENGINE.examples,
            "tiers": {k: {"label": v["label"], **{m: v["test"][m] for m in ("roc_auc", "recall", "precision", "specificity")}}
                      for k, v in ENGINE.card["tiers"].items()}}


@app.get("/api/model-card")
def model_card():
    return ENGINE.card


@app.post("/api/assess")
def assess(req: AssessRequest):
    try:
        result = ENGINE.assess(req.inputs)
    except InputError as e:
        raise HTTPException(422, str(e))
    aid = uuid.uuid4().hex[:12]
    ASSESSMENTS[aid] = result
    while len(ASSESSMENTS) > MAX_CACHED: ASSESSMENTS.popitem(last=False)
    return {"id": aid, **result}


@app.get("/api/report/{aid}")
async def report(aid: str, audience: str = "clinician"):
    if audience not in AUDIENCES: raise HTTPException(422, "audience must be clinician or patient")
    S = ASSESSMENTS.get(aid)
    if S is None: raise HTTPException(404, "assessment expired; run it again")

    async def events():
        async for ev in stream_report(S, audience):
            yield f"data: {json.dumps(ev)}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
