"""Scoring for Eve11 Climate Memory.

    I = (E · s) / c²

c² is relational impedance, the cost of meaning crossing between sources and
people (Stevens, v2, DOI 10.5281/zenodo.15763633). Lower is better, which is
why it divides. Here it is worked out as a connection cost:

    c² = 1 − (0.5 lineage_fidelity + 0.3 trust_channel + 0.2 (1 − contradiction_rate))

with a floor of 0.05, so that a near-perfect connection cannot make I explode.
The Mnemonic Deliberation Dashboard and field-dashboard use the same shape and
the same floor, with conversational parts in place of these.

Every score in a ledger record is computed here from its parts. Nothing is
typed in by hand: `ledger.verify` recomputes each one and reports a mismatch.
"""
from __future__ import annotations

C2_FLOOR = 0.05


def coherence(semantic_alignment: float, recurrence_index: float, cross_modal_agreement: float) -> float:
    return 0.5 * semantic_alignment + 0.3 * recurrence_index + 0.2 * cross_modal_agreement


def connection_cost(lineage_fidelity: float, trust_channel: float, contradiction_rate: float) -> float:
    """c², relational impedance. Lower is better; contradiction raises it."""
    raw = 1 - (0.5 * lineage_fidelity + 0.3 * trust_channel + 0.2 * (1 - contradiction_rate))
    return max(raw, C2_FLOOR)


def identity_residue(E_kwh: float, s_coh: float, conn_cost: float) -> float:
    """I = (E · s) / c². Not capped."""
    return (E_kwh * s_coh) / max(conn_cost, C2_FLOOR)


def mnemonic_density(I: float, E_kwh: float, curator_hours: float, lam: float = 0.5) -> float:
    """MD = I per unit of energy spent, counting curator time at lam kWh-equivalent per hour."""
    denom = E_kwh + lam * curator_hours
    return I / denom if denom > 0 else 0.0


def S_total(sa: float, ri: float, cma: float, lf: float, tc: float) -> float:
    """Promotion score: one of the two gates a motif must pass before stewards are asked."""
    return 0.35 * sa + 0.25 * ri + 0.20 * cma + 0.10 * lf + 0.10 * tc


def compute_scores(E: dict, s_parts: dict, c2_parts: dict) -> dict:
    """Build the full `scores` block of a record from its parts. Rounded to 4 places."""
    r = lambda x: round(x, 4)
    s = coherence(s_parts["semantic_alignment"], s_parts["recurrence_index"], s_parts["cross_modal_agreement"])
    c2 = connection_cost(c2_parts["lineage_fidelity"], c2_parts["trust_channel"], c2_parts["contradiction_rate"])
    I = identity_residue(E["kwh"], s, c2)
    MD = mnemonic_density(I, E["kwh"], E["curator_hours"])
    return {
        "E": dict(E),
        "s": {**s_parts, "coherence": r(s)},
        "c2": {**c2_parts, "connection_cost": r(c2)},
        "I": r(I),
        "MD": r(MD),
    }


if __name__ == "__main__":
    out = compute_scores(
        {"kwh": 0.5, "tokens": 0, "curator_hours": 0.5},
        {"semantic_alignment": 0.8, "recurrence_index": 0.7, "cross_modal_agreement": 0.75},
        {"lineage_fidelity": 0.9, "trust_channel": 0.85, "contradiction_rate": 0.06},
    )
    print(f"s={out['s']['coherence']}  c²={out['c2']['connection_cost']}  I={out['I']}  MD={out['MD']}")
