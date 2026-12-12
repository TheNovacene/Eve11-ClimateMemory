"""Optional model reading: does a field note agree with what the sensors say?

`cross_modal_agreement` and `contradiction_rate` were typed in by hand in v0.3.
A person's note ("boots soaked through every day; the ford was impassable by
Thursday") rarely shares words with a sensor statement ("rainfall well above
normal"), so word matching cannot fill them in. A model can read the meaning.

For each sensor statement, Claude Opus 5.5 says whether the note supports it,
contradicts it, is silent on it, or can't tell, and must quote the note. Plain
code then checks every quote appears in the note, word for word, and discards
any judgement whose quote is not there.

    cross_modal_agreement = supports / (supports + contradicts)
    contradiction_rate    = contradicts / (supports + contradicts)

Sealed by default (Sovereign Opacity, the Right to Be Unread): a note is sent
only when its consent scope allows model reading AND its custodian has written
a current grant naming the model and the purpose. The note itself never enters
the ledger: only its sha256 and the counts do (Glyphonics Layer 1).

    ant auth login            # or: export ANTHROPIC_API_KEY=...
    python -m pipeline.field_notes examples/field_notes/n2.txt \
        --statements examples/field_notes/statements.json \
        --consent examples/field_notes/consent.json --grant grant.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from .ledger import load_governance, sha256
from .seal import Grant, SealedError, check_grant

MODEL = "claude-opus-5-5"
Verdict = Literal["supports", "contradicts", "silent", "cant_tell"]


class Judgement(BaseModel):
    statement_id: str
    verdict: Verdict
    quote: str   # copied exactly from the note; empty when silent
    reason: str


class Reading(BaseModel):
    judgements: list[Judgement]


SYSTEM = """You compare a person's field note with statements derived from sensor data, for a climate memory ledger.

For each statement, decide whether the note supports it, contradicts it, or is silent on it. Judge meaning, not shared words: "boots soaked every day" supports "rainfall well above normal".

Rules:
- For supports or contradicts, quote the words in the note that show it, copied exactly, character for character. A program checks every quote and discards any judgement whose quote is not in the note.
- If the note does not speak to a statement, answer "silent" with an empty quote.
- If you are not sure, answer "cant_tell". An honest "cant_tell" is better than a confident guess.
- Judge only what the note says. Do not use outside knowledge of the weather."""


def normalise(s: str) -> str:
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", s).strip().lower()


def quote_in(quote: str, text: str) -> bool:
    q = normalise(quote)
    return bool(q) and q in normalise(text)


def check_consent(consent: dict, gov: dict, now: datetime | None = None) -> None:
    """The note's own consent must allow model reading, before any grant is looked at."""
    now = now or datetime.now(timezone.utc)
    if consent.get("scope") not in gov["model_reading"]["allowed_scopes"]:
        raise SealedError(f"Sealed: consent scope {consent.get('scope')!r} does not allow model reading.")
    exp = consent.get("expires")
    if exp and now >= datetime.fromisoformat(exp.replace("Z", "+00:00")):
        raise SealedError(f"Sealed: consent expired at {exp}.")


def build_prompt(note: str, statements: list[dict]) -> str:
    st = "\n".join(f"- {s['id']}: {s['statement']}" for s in statements)
    return f"<note>\n{note}\n</note>\n\nStatements from the sensors:\n{st}"


def verify(reading: Reading, note: str, statements: list[dict]) -> tuple[list[Judgement], int]:
    ids = {s["id"] for s in statements}
    kept, dropped = [], 0
    for j in reading.judgements:
        if j.statement_id not in ids:
            dropped += 1
        elif j.verdict in ("silent", "cant_tell") or quote_in(j.quote, note):
            kept.append(j)
        else:
            dropped += 1
    return kept, dropped


def summarise(kept: list[Judgement], dropped: int) -> dict:
    """Content-free: counts and the two derived parts. Safe to write to the ledger."""
    n = {v: sum(j.verdict == v for j in kept) for v in ("supports", "contradicts", "silent", "cant_tell")}
    decided = n["supports"] + n["contradicts"]
    return {**n, "dropped_for_unverified_quote": dropped,
            "cross_modal_agreement": round(n["supports"] / decided, 4) if decided else None,
            "contradiction_rate": round(n["contradicts"] / decided, 4) if decided else None,
            "verdicts": {j.statement_id: j.verdict for j in kept}}


def read(note_path: Path, statements: list[dict], consent: dict, grant: Grant | None, client=None) -> dict:
    gov, policy_version = load_governance()
    check_consent(consent, gov)
    check_grant(grant, reader=MODEL)   # at the moment of action, before any client exists
    note_bytes = note_path.read_bytes()
    note = note_bytes.decode("utf-8")

    if client is None:
        import anthropic
        client = anthropic.Anthropic()
    response = client.beta.messages.parse(
        model=MODEL,
        max_tokens=8000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "high"},
        system=SYSTEM,
        messages=[{"role": "user", "content": build_prompt(note, statements)}],
        output_format=Reading,
    )
    if response.stop_reason == "refusal" or response.parsed_output is None:
        raise RuntimeError(f"No reading: stop_reason={response.stop_reason}")
    kept, dropped = verify(response.parsed_output, note, statements)
    return {
        "input_hash": sha256(note_bytes),
        "policy_version": policy_version,
        "model_version": getattr(response, "model", MODEL),
        "grant": {"reader": grant.reader, "purpose": grant.purpose, "expires": grant.expires},
        "summary": summarise(kept, dropped),                 # content-free: may enter the ledger
        "judgements": [j.model_dump() for j in kept],        # quotes the note: stays with the custodian
    }


def word_overlap_baseline(note: str, statements: list[dict]) -> dict:
    """The v0.3-style alternative, for comparison: 'supports' if two or more content words are shared."""
    words = lambda t: {w for w in re.findall(r"[a-z]{4,}", t.lower())}
    nw = words(note)
    return {s["id"]: ("supports" if len(words(s["statement"]) & nw) >= 2 else "silent") for s in statements}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("note", type=Path)
    ap.add_argument("--statements", type=Path, required=True)
    ap.add_argument("--consent", type=Path, required=True, help="the note's consent block (JSON)")
    ap.add_argument("--grant", type=Path, help="grant written by the note's custodian (see grant.example.json)")
    ap.add_argument("--out", type=Path, help="where to write the reading (it contains quotes)")
    a = ap.parse_args(argv)
    statements = json.loads(a.statements.read_text(encoding="utf-8"))
    consent = json.loads(a.consent.read_text(encoding="utf-8"))
    try:
        result = read(a.note, statements, consent, Grant.load(a.grant) if a.grant else None)
    except PermissionError as e:
        print(e, file=sys.stderr)
        return 2
    out = json.dumps(result, indent=2, ensure_ascii=False)
    if a.out:
        a.out.write_text(out, encoding="utf-8")
        print(json.dumps(result["summary"], indent=2))
    else:
        print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
