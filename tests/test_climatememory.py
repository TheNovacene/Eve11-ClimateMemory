import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import jsonschema
import pytest

from pipeline import field_notes as fn
from pipeline.ledger import GENESIS, append, load_governance, read, record_hash, verify
from pipeline.pipeline import promote, triage
from pipeline.scoring import C2_FLOOR, compute_scores, connection_cost, identity_residue
from pipeline.seal import Grant, SealedError

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "examples" / "ledger_sample.know.ndjson"
NOTES = ROOT / "examples" / "field_notes"
GOV, POLICY = load_governance()


def ledger():
    return read(SAMPLE)


# --- c² direction -----------------------------------------------------------

def test_impedance_lower_is_better():
    good = connection_cost(0.95, 0.9, 0.02)
    bad = connection_cost(0.4, 0.3, 0.5)
    assert good < bad
    assert identity_residue(0.5, 0.8, good) > identity_residue(0.5, 0.8, bad)


def test_floor_and_uncapped():
    assert connection_cost(1, 1, 0) == C2_FLOOR
    assert identity_residue(2.0, 0.9, C2_FLOOR) > 1


# --- the ledger ---------------------------------------------------------------

def test_sample_verifies_and_matches_schema():
    recs = ledger()
    assert verify(recs, GOV) == []
    assert recs[0]["prev_hash"] == GENESIS
    schema = json.loads((ROOT / "schema" / "schema_v0.4.json").read_text())
    for r in recs:
        jsonschema.validate(r, schema)
        assert r["policy_version"] == POLICY


def test_tampering_is_caught():
    recs = ledger()
    recs[1]["signal"]["summary"] = "changed after sealing"
    assert any("curr_hash" in p for p in verify(recs, GOV))


def test_hand_typed_scores_are_caught():
    recs = ledger()
    recs[1]["scores"]["I"] = 9.99
    recs[1]["curr_hash"] = record_hash(recs[1])  # even when re-sealed
    found = verify(recs, GOV)
    assert any("scores do not follow" in p for p in found)


def test_broken_chain_is_caught():
    recs = ledger()
    del recs[1]
    assert any("prev_hash" in p for p in verify(recs, GOV))


def test_missing_provenance_only_allowed_when_illustrative():
    recs = ledger()
    recs[0]["governance"]["flags"] = ["CARE_OK"]
    recs[0]["curr_hash"] = record_hash(recs[0])
    assert any("provenance hash" in p for p in verify(recs, GOV))


# --- promotion is a steward decision --------------------------------------------

def test_code_never_promotes_and_quorum_is_enforced():
    recs = ledger()[:2]
    cand = recs[1]
    assert triage(cand, GOV) == "eligible"
    with pytest.raises(PermissionError):  # high-impact: all four must sign
        promote(recs, cand, by=["Data", "Ecology"], gov=GOV, policy_version=POLICY)
    rec = promote(recs, cand, by=["Data", "Ecology", "Story", "Ritual"], gov=GOV, policy_version=POLICY)
    assert rec["record_type"] == "motif.promoted" and verify(recs, GOV) == []


def test_ineligible_motif_cannot_be_promoted():
    recs = ledger()[:2]
    weak = copy.deepcopy(recs[1])
    weak["scores"] = compute_scores(weak["scores"]["E"],
                                    {"semantic_alignment": 0.3, "recurrence_index": 0.3, "cross_modal_agreement": 0.3},
                                    {"lineage_fidelity": 0.5, "trust_channel": 0.5, "contradiction_rate": 0.1})
    with pytest.raises(ValueError):
        promote(recs, weak, by=["Data", "Ecology", "Story", "Ritual"], gov=GOV, policy_version=POLICY)


# --- the sealed field-note reading ------------------------------------------------

STATEMENTS = json.loads((NOTES / "statements.json").read_text())
PUBLIC = json.loads((NOTES / "consent.json").read_text())
GRANT = Grant(custodian="test", reader=fn.MODEL, purpose="test", action="model.submit", expires="2999-01-01T00:00:00Z")


class Refuses:
    """A stand-in client that fails the test if anything is sent."""
    @property
    def beta(self):
        raise AssertionError("a model was called")


class Scripted:
    def __init__(self, judgements):
        self.reading = fn.Reading(judgements=[fn.Judgement(**j) for j in judgements])

    @property
    def beta(self):
        return SimpleNamespace(messages=SimpleNamespace(parse=lambda **kw: SimpleNamespace(
            stop_reason="end_turn", parsed_output=self.reading, model=kw["model"])))


@pytest.mark.parametrize("consent,grant", [
    (PUBLIC, None),
    ({**PUBLIC, "scope": "private"}, GRANT),
    ({**PUBLIC, "expires": "2001-01-01T00:00:00Z"}, GRANT),
    (PUBLIC, Grant("test", "someone-else", "test", "model.submit", "2999-01-01T00:00:00Z")),
    (PUBLIC, Grant("test", fn.MODEL, "test", "model.submit", "2001-01-01T00:00:00Z")),
])
def test_sealed_unless_consent_and_current_grant(consent, grant):
    with pytest.raises(SealedError):
        fn.read(NOTES / "n2.txt", STATEMENTS, consent, grant, client=Refuses())


def test_invented_quotes_are_discarded_and_summary_is_content_free():
    client = Scripted([
        {"statement_id": "S1", "verdict": "supports", "quote": "Boots soaked through every single day", "reason": "r"},
        {"statement_id": "S2", "verdict": "supports", "quote": "the river burst its banks", "reason": "invented"},
        {"statement_id": "S3", "verdict": "silent", "quote": "", "reason": "r"},
    ])
    out = fn.read(NOTES / "n2.txt", STATEMENTS, PUBLIC, GRANT, client=client)
    s = out["summary"]
    assert s["supports"] == 1 and s["dropped_for_unverified_quote"] == 1
    assert s["cross_modal_agreement"] == 1.0 and s["contradiction_rate"] == 0.0
    note = (NOTES / "n2.txt").read_text()
    assert not any(w in json.dumps(s) for w in ("Boots", "soaked", "ford"))
    assert out["input_hash"].startswith("sha256:") and note not in json.dumps(out["summary"])


def test_word_overlap_baseline_misses_paraphrase():
    key = json.loads((NOTES / "key.json").read_text())
    base = fn.word_overlap_baseline((NOTES / "n2.txt").read_text(), STATEMENTS)
    assert base != key["n2"]  # the gap the model reading is meant to close
