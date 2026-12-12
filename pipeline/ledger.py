"""The .know ledger: an append-only, hash-chained record of what the field remembers.

Each record carries:

    prev_hash       the curr_hash of the record before it (or GENESIS)
    curr_hash       sha256 of the record itself, in canonical JSON, without curr_hash
    policy_version  sha256 of governance/governance.yaml when the record was made
    engine_version  the version of this code
    model_version   the model that contributed to the record, or null
    operator_response   who decided what, and when (null for machine-only records)

These are the audit fields the Glyphonics paper asks of its Layer 4 ledger
(Zenodo 20233610), where this ledger is named as the reference.

`verify` recomputes every hash and every score and checks the promotion
quorum. It reports problems; it never repairs them.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Iterable

import yaml

from .scoring import compute_scores

ENGINE_VERSION = "climatememory-0.4.0"
GENESIS = "sha256:" + "0" * 64
ROOT = Path(__file__).resolve().parent.parent
GOVERNANCE = ROOT / "governance" / "governance.yaml"


def sha256(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def canonical(record: dict) -> bytes:
    body = {k: v for k, v in record.items() if k != "curr_hash"}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def record_hash(record: dict) -> str:
    return sha256(canonical(record))


def load_governance(path: Path = GOVERNANCE) -> tuple[dict, str]:
    raw = Path(path).read_bytes()
    return yaml.safe_load(raw), sha256(raw)


def read(path: Path) -> list[dict]:
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [json.loads(l) for l in lines if l.strip()]


def seal_record(record: dict, prev_hash: str) -> dict:
    """Set prev_hash and curr_hash. Returns a new dict."""
    rec = dict(record)
    rec["prev_hash"] = prev_hash
    rec["curr_hash"] = record_hash(rec)
    return rec


def append(records: list[dict], record: dict) -> dict:
    """Chain `record` onto `records` (in memory) and return it."""
    prev = records[-1]["curr_hash"] if records else GENESIS
    rec = seal_record(record, prev)
    records.append(rec)
    return rec


def write(path: Path, records: Iterable[dict]) -> None:
    Path(path).write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")


def quorum_met(record: dict, gov: dict) -> bool:
    resp = record.get("operator_response") or {}
    signed = set(resp.get("by", []))
    high = bool(record.get("signal", {}).get("features", {}).get("impact_markers"))
    need = set(gov["promotion_quorum"]["high_impact" if high else "standard"])
    return resp.get("decision") == "promote" and need <= signed


def verify(records: list[dict], gov: dict | None = None) -> list[str]:
    """Every problem found, as plain sentences. An empty list means the ledger holds."""
    gov = gov or load_governance()[0]
    problems = []
    prev = GENESIS
    for n, r in enumerate(records, 1):
        rid = r.get("record_id", f"line {n}")
        if r.get("prev_hash") != prev:
            problems.append(f"{rid}: prev_hash does not match the record before it")
        if r.get("curr_hash") != record_hash(r):
            problems.append(f"{rid}: curr_hash does not match the record (it was changed after sealing)")
        prev = r.get("curr_hash")

        sc = r.get("scores")
        if sc:
            parts_s = {k: sc["s"][k] for k in ("semantic_alignment", "recurrence_index", "cross_modal_agreement")}
            parts_c = {k: sc["c2"][k] for k in ("lineage_fidelity", "trust_channel", "contradiction_rate")}
            if compute_scores(sc["E"], parts_s, parts_c) != sc:
                problems.append(f"{rid}: scores do not follow from their parts")

        if r.get("record_type") == "motif.promoted" and not quorum_met(r, gov):
            problems.append(f"{rid}: promoted without the stewards' quorum")

        illustrative = "ILLUSTRATIVE" in r.get("governance", {}).get("flags", [])
        for s in r.get("sources", []):
            if "provenance_sig" in s and not s["provenance_sig"] and not illustrative:
                problems.append(f"{rid}: source {s.get('source_id')} has no provenance hash")
    return problems


if __name__ == "__main__":
    import sys
    path = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "examples" / "ledger_sample.know.ndjson")
    found = verify(read(path))
    print("\n".join(found) if found else f"{path.name}: {len(read(path))} records; chain, scores and quorum hold.")
    raise SystemExit(1 if found else 0)
