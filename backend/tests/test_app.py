import json

import pytest
from fastapi.testclient import TestClient

from app import app, ENGINE

client = TestClient(app)
BASE = {"age": 26, "height_cm": 158, "weight_kg": 68, "cycle_irregular": 1}


def ex(label):
    return next(e for e in ENGINE.examples if e["label"] == label)


def test_schema_lists_fields_and_tiers():
    r = client.get("/api/schema").json()
    names = {f["name"] for f in r["fields"]}
    assert {"age", "waist_cm", "amh", "foll_l"} <= names
    assert set(r["tiers"]) == {"clinical", "clinical_lab", "clinical_usg", "full"}


@pytest.mark.parametrize("extra,tier", [({}, "clinical"), ({"amh": 9.1}, "clinical_lab"),
                                        ({"foll_l": 14, "foll_r": 12}, "clinical_usg"), ({"amh": 9.1, "foll_l": 14}, "full")])
def test_tier_routing(extra, tier):
    r = client.post("/api/assess", json={"inputs": {**BASE, **extra}})
    assert r.status_code == 200, r.text
    assert r.json()["tier"] == tier


def test_required_and_unknown_fields_rejected():
    assert client.post("/api/assess", json={"inputs": {"age": 30}}).status_code == 422
    assert client.post("/api/assess", json={"inputs": {**BASE, "testosterone": 2}}).status_code == 422


def test_out_of_range_value_is_dropped_with_warning():
    r = client.post("/api/assess", json={"inputs": {**BASE, "amh": 500}}).json()
    assert r["tier"] == "clinical" and any("AMH" in w for w in r["warnings"])


def test_examples_order_by_risk_and_output_shape():
    hi = client.post("/api/assess", json={"inputs": ex("Classic presentation")["inputs"]}).json()
    lo = client.post("/api/assess", json={"inputs": ex("Low risk")["inputs"]}).json()
    assert hi["probability"] > hi["threshold"] > lo["probability"]
    assert hi["screen_positive"] and not lo["screen_positive"]
    assert hi["phenotype"] and lo["phenotype"] is None
    assert len(hi["similar_cases"]) == 5 and 1 <= len(hi["sources"]) <= 9
    assert abs(sum(d["share"] for d in hi["drivers"]) - 1) < 1e-6
    assert hi["rotterdam"]["criteria_met"] >= 2


def test_bmi_derived_from_height_and_weight():
    r = client.post("/api/assess", json={"inputs": BASE}).json()
    assert abs(r["derived"]["bmi"] - 68 / 1.58 ** 2) < 0.01


@pytest.mark.parametrize("audience", ["clinician", "patient"])
def test_template_report_is_cited(audience):
    aid = client.post("/api/assess", json={"inputs": ex("Classic presentation")["inputs"]}).json()["id"]
    with client.stream("GET", f"/api/report/{aid}?audience={audience}") as r:
        events = [json.loads(line[6:]) for line in r.iter_lines() if line.startswith("data: ")]
    text = next(e["text"] for e in events if e["type"] == "replace")
    assert events[-1] == {"type": "done", "generator": "template"}
    cites = [int(c) for c in __import__("re").findall(r"\[S(\d+)\]", text)]
    n_src = len(ENGINE.assess(ex("Classic presentation")["inputs"])["sources"])
    assert len(cites) >= 3 and all(1 <= c <= n_src for c in cites)
    if audience == "patient":
        assert "SHAP" not in text and "threshold" not in text


def test_unknown_report_id_404():
    assert client.get("/api/report/nope").status_code == 404
