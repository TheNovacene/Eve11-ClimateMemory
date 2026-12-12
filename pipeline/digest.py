"""Render a weekly digest from the promoted motifs in a ledger.

Refuses to render from a ledger that does not verify: a digest is only as
good as the chain under it.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

from .ledger import ROOT, read, verify

HEADER = """# What the River Remembers: weekly digest
Bioregion: {bioregion} | Week ending: {week_end}

New promoted motifs: {count}
"""


def render_digest(bioregion: str, motifs: list[dict], week_end: str | None = None) -> str:
    out = [HEADER.format(bioregion=bioregion, week_end=week_end or date.today().isoformat(), count=len(motifs))]
    for m in motifs:
        fam = m["signal"]["features"].get("motif_family", "(unnamed)")
        by = ", ".join((m.get("operator_response") or {}).get("by", []))
        out.append(f"- **{fam}**: {m['signal']['summary']} (signed by {by}; I = {m['scores']['I']})")
    if any("ILLUSTRATIVE" in m["governance"]["flags"] for m in motifs):
        out.append("\nIllustrative records only. Nothing here is an observation.")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "examples" / "ledger_sample.know.ndjson"
    records = read(path)
    problems = verify(records)
    if problems:
        print("The ledger does not verify, so no digest:\n" + "\n".join(problems), file=sys.stderr)
        raise SystemExit(1)
    motifs = [r for r in records if r["record_type"] == "motif.promoted"]
    print(render_digest(records[0]["bioregion"], motifs))
