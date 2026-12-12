"""The daily loop: check a motif against the guardrails and gates, then wait for stewards.

Code decides only whether a motif is *eligible*. Promotion is a steward
decision, recorded in `operator_response` and checked against the quorum in
governance.yaml. The machine never promotes on its own.
"""
from __future__ import annotations

from datetime import datetime, timezone

from .ledger import ENGINE_VERSION, append, load_governance, quorum_met
from .scoring import S_total


def violates_guardrails(rec: dict, gov: dict) -> bool:
    sec = gov["security"]
    return (rec.get("risk", {}).get("adversarial_score", 0) > sec["adversarial_threshold"]
            or rec.get("scores", {}).get("c2", {}).get("contradiction_rate", 0) > sec["contradiction_rate_max"])


def promotion_score(rec: dict) -> float:
    s, c2 = rec["scores"]["s"], rec["scores"]["c2"]
    return S_total(s["semantic_alignment"], s["recurrence_index"], s["cross_modal_agreement"],
                   c2["lineage_fidelity"], c2["trust_channel"])


def eligible(rec: dict, gov: dict) -> bool:
    g = gov["promotion_gates"]
    return (promotion_score(rec) >= g["s_total_min"]
            and rec["scores"]["c2"]["connection_cost"] <= g["connection_cost_max"])


def triage(rec: dict, gov: dict) -> str:
    """quarantine, eligible or candidate. Never 'promoted'."""
    if violates_guardrails(rec, gov):
        return "quarantine"
    return "eligible" if eligible(rec, gov) else "candidate"


def promote(ledger: list[dict], candidate: dict, by: list[str], note: str = "",
            at: str | None = None, gov: dict | None = None, policy_version: str | None = None) -> dict:
    """Record the stewards' decision to promote. Refuses if the motif is not eligible
    or the signatures do not meet the quorum."""
    if gov is None or policy_version is None:
        gov, policy_version = load_governance()
    if triage(candidate, gov) != "eligible":
        raise ValueError(f"{candidate['record_id']} is not eligible: {triage(candidate, gov)}")
    rec = {k: v for k, v in candidate.items() if k not in ("prev_hash", "curr_hash")}
    rec.update(
        record_type="motif.promoted",
        lineage={**rec.get("lineage", {}), "parents": [candidate["record_id"]]},
        record_id=candidate["record_id"] + "-P",
        policy_version=policy_version,
        engine_version=ENGINE_VERSION,
        operator_response={"by": sorted(by), "decision": "promote",
                           "at": at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
                           "note": note},
    )
    if not quorum_met(rec, gov):
        raise PermissionError(f"Quorum not met: signed by {sorted(by)}")
    return append(ledger, rec)


if __name__ == "__main__":
    from pathlib import Path
    from .ledger import ROOT, read
    gov, _ = load_governance()
    for rec in read(ROOT / "examples" / "ledger_sample.know.ndjson"):
        if rec["record_type"] == "motif.candidate":
            print(f"{rec['record_id']}: {triage(rec, gov)} (S_total {promotion_score(rec):.3f}, "
                  f"c² {rec['scores']['c2']['connection_cost']})")
