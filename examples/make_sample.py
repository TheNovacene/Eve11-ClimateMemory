"""Build examples/ledger_sample.know.ndjson through the real pipeline.

Every value here is illustrative, not an observation: the place, the readings
and the motif are made up to show the shape of a ledger. The scores, hashes
and quorum check are real: they are computed by the same code a live ledger
would use, so `python -m pipeline.ledger` can verify them.

    python examples/make_sample.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.ledger import ENGINE_VERSION, append, load_governance, write  # noqa: E402
from pipeline.pipeline import promote, triage  # noqa: E402
from pipeline.scoring import compute_scores  # noqa: E402

gov, policy_version = load_governance()
PLACE = {"bioregion": "Wessex-Chalk-Heath", "place_id": "illustrative-chalk-stream-01"}
GOV = {"dao_cell": gov["dao_cell"], "ssnz": True}
AUDIT = {"policy_version": policy_version, "engine_version": ENGINE_VERSION, "model_version": None,
         "operator_response": None}
SOURCES = [
    {"source_id": "example_air_temperature", "modality": "model", "uri": None, "licence": "illustrative",
     "provenance_sig": None, "consent": {"owner": "illustrative", "scope": "public", "care": ["CollectiveBenefit"], "expires": None}},
    {"source_id": "example_river_gauge", "modality": "sensor", "uri": None, "licence": "illustrative",
     "provenance_sig": None, "consent": {"owner": "illustrative", "scope": "public", "care": ["CollectiveBenefit"], "expires": None}},
]

ledger: list[dict] = []

append(ledger, {
    "version": "0.4", "record_type": "ingest.event", **PLACE,
    "timestamp_utc": "2026-10-20T00:00:00Z", "sources": SOURCES,
    "signal": {"features": {"TmeanC": 9.2, "rain_mm": 38.5, "river_level_m": 2.43}, "glyphons": ["∾"],
               "summary": "Illustrative: a wet, cool pulse; river level rising."},
    "scores": compute_scores({"kwh": 0.12, "tokens": 0, "curator_hours": 0.05},
                             {"semantic_alignment": 0.61, "recurrence_index": 0.42, "cross_modal_agreement": 0.67},
                             {"lineage_fidelity": 0.92, "trust_channel": 0.8, "contradiction_rate": 0.06}),
    "lineage": {"parents": [], "siblings": [], "children": []},
    "governance": {**GOV, "stewards": ["Data"], "flags": ["ILLUSTRATIVE", "CARE_OK"]},
    "risk": {"adversarial_score": 0.08, "privacy_risk": "low", "misuse_notes": None},
    "record_id": "EX-0001", **AUDIT, "notes": "",
})

candidate = append(ledger, {
    "version": "0.4", "record_type": "motif.candidate", **PLACE,
    "timestamp_utc": "2026-10-22T18:30:00Z",
    "window": {"start": "2026-10-18T00:00:00Z", "end": "2026-10-22T12:00:00Z"},
    "sources": [{"source_id": "example_air_temperature"}, {"source_id": "example_river_gauge"},
                {"source_id": "example_field_note"}],
    "signal": {"features": {"motif_family": "Warm-Wet-FastRise (illustrative)",
                            "impact_markers": ["footpath_submergence"]},
               "glyphons": ["⊛", "∾", "⟁"],
               "summary": "Illustrative: a warm, wet five-day pulse followed by a fast river rise."},
    "scores": compute_scores({"kwh": 0.52, "tokens": 0, "curator_hours": 0.8},
                             {"semantic_alignment": 0.81, "recurrence_index": 0.74, "cross_modal_agreement": 0.79},
                             {"lineage_fidelity": 0.93, "trust_channel": 0.9, "contradiction_rate": 0.06}),
    "lineage": {"parents": ["EX-0001"], "siblings": [], "children": []},
    "governance": {**GOV, "stewards": ["Data"], "flags": ["ILLUSTRATIVE", "CARE_OK"]},
    "risk": {"adversarial_score": 0.07, "privacy_risk": "low", "misuse_notes": None},
    "record_id": "EX-0002", **AUDIT, "notes": "",
})
assert triage(candidate, gov) == "eligible"

promote(ledger, candidate, by=["Data", "Ecology", "Story", "Ritual"],
        note="Illustrative sign-off; no notice was sent.", at="2026-10-23T09:00:00+00:00",
        gov=gov, policy_version=policy_version)

out = ROOT / "examples" / "ledger_sample.know.ndjson"
write(out, ledger)
print(f"wrote {len(ledger)} records to {out.relative_to(ROOT)}")
