# Eve¹¹ Climate Memory

An open record format for what a bioregion remembers. Sensor readings, satellite data and people's field notes are scored by **I = (E · s) / c²** and kept in a hash-chained ledger that anyone can check.

It is the reference audit ledger (Layer 4) in *Glyphonics and the Next Frontier of Threat Intelligence* (Stevens, 2026, [Zenodo 20233610](https://zenodo.org/records/20233610)).

**Maturity: early prototype.** Every record in this repository is illustrative and flagged `ILLUSTRATIVE`. Nothing here is an observation. It is not a forecasting tool.

The project page is in `docs/` (served by GitHub Pages if it is switched on for that folder).

## The equation

| | | Here |
|---|---|---|
| **E** | Energy | kWh spent, model tokens and curator hours |
| **s** | Symbolic coherence | `0.5 semantic_alignment + 0.3 recurrence_index + 0.2 cross_modal_agreement` |
| **c²** | Relational impedance | `1 − (0.5 lineage_fidelity + 0.3 trust_channel + 0.2 (1 − contradiction_rate))`, floor 0.05. **Lower is better**, which is why it divides. |
| **I** | Identity residue | `(E · s) / c²`, not capped |
| **MD** | Mnemonic density | `I / (kWh + 0.5 × curator hours)` |

c² follows the v2 paper ([DOI 10.5281/zenodo.15763633](https://doi.org/10.5281/zenodo.15763633)), which is the canonical source. The Mnemonic Deliberation Dashboard and field-dashboard use the same shape and floor, with conversational parts in place of these.

## What changed in v0.4

- **The hashes are real.** `prev_hash` and `curr_hash` were placeholders (`sha256:prevhash1`). Each record now carries the sha256 of the one before it, so a change after the fact breaks the chain where it was made.
- **Scores are computed, never typed.** In v0.3 the sample's stored scores did not follow from their own parts (one record said I = 2.45 where its parts give 0.6). `python -m pipeline.ledger` now recomputes every score and reports any that disagree.
- **Audit fields.** Every record carries `policy_version` (the sha256 of `governance.yaml`), `engine_version`, `model_version` and `operator_response`, as the Glyphonics paper asks of a Layer 4 ledger.
- **Stewards promote, code does not.** The v0.3 pipeline promoted motifs itself. Now code says only whether a motif is eligible, and promotion needs the quorum in `governance.yaml` (both Data and Ecology; all four stewards for a high-impact motif).
- **A real schema.** `schema/schema_v0.4.json` is a JSON Schema the tests validate against. v0.3 is kept for reference.
- **Honest samples.** The sample ledger is built by `examples/make_sample.py` through the real code. Its place and readings are made up and say so; the claim that it "echoes 2014/1997" and the note that a notice was posted are gone.

## Field notes are sealed by default

The ledger follows Sovereign Opacity, the Right to Be Unread ([agent-boundary-experiments](https://github.com/TheNovacene/agent-boundary-experiments)).

- A person's note never enters a record. Its sha256 does, as `provenance_sig`, with the counts derived from it.
- The optional reading by Claude Opus 5.5 (`pipeline/field_notes.py`) asks, for each sensor statement, whether the note supports it, contradicts it or is silent. It runs only if the note's consent scope allows it (`model_reading.allowed_scopes` in `governance.yaml`) **and** its custodian has written a current grant naming the model and the purpose. Both are checked before any client exists.
- Every judgement must quote the note. Plain code checks the quote is there and discards the judgement if not.
- The output's `summary` is content-free and may enter the ledger. Its `judgements` quote the note and stay with the custodian.

## What has been tested, and what has not

| Claim | Status |
|---|---|
| c² points the right way; I is not capped | Tested in code |
| Tampering, hand-typed scores and broken chains are caught | Tested in code |
| Code cannot promote without the stewards' quorum, or promote an ineligible motif | Tested in code |
| No model reads a note without consent and a current grant | Tested in code, with a stand-in that fails if called |
| Invented quotes are discarded; the summary is content-free | Tested in code, with a scripted stand-in |
| Word matching can tell whether a note agrees with the sensors | **No.** 9 of 18 verdicts right on the six synthetic notes |
| The model reading can | **Not yet run.** See the draft in `PREDICTIONS.md` |
| Any of this works on real bioregional data | **Not tested.** No real data has been ingested |

## Run it

```bash
git clone https://github.com/TheNovacene/Eve11-ClimateMemory.git
cd Eve11-ClimateMemory
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m pipeline.ledger         # verify the sample ledger
python -m pipeline.pipeline       # triage the candidate motifs
python -m pipeline.digest         # weekly digest (refuses an unverified ledger)
python -m pytest -q               # 16 tests
```

The field-note reading costs money and sends a note to Anthropic, so it runs only when you choose, from your own terminal, with your own credentials:

```bash
ant auth login                    # or: export ANTHROPIC_API_KEY=...
cp grant.example.json grant.json  # edit it: you are the custodian
python -m pipeline.field_notes examples/field_notes/n2.txt \
  --statements examples/field_notes/statements.json \
  --consent examples/field_notes/consent.json \
  --grant grant.json --out reading-n2.json
```

## Files

| Path | What it is |
|---|---|
| `pipeline/scoring.py` | The equation and its parts |
| `pipeline/ledger.py` | Hash chain, audit fields, `verify` |
| `pipeline/pipeline.py` | Guardrails, eligibility, steward promotion |
| `pipeline/field_notes.py` | Optional sealed model reading of a note |
| `pipeline/seal.py` | The grant check |
| `pipeline/digest.py` | Weekly digest |
| `schema/schema_v0.4.json` | The record format |
| `governance/governance.yaml` | Stewards, quorum, gates, consent rules |
| `examples/` | Illustrative ledger, its builder, synthetic field notes and their key |
| `docs/` | The project page |

## Ethics

- CARE Principles for Indigenous Data Governance are part of every source's consent block.
- SSNZ (Synthetic Solidarity Null Zones) keep boundaries clear and prevent identity enmeshment.
- Public outputs say "the field remembers", never "the model believes".

## Citation

> Stevens, K. & Eve11 (2026). *Eve11 Climate Memory v0.4* [Repository]. The Novacene Ltd. https://github.com/TheNovacene/Eve11-ClimateMemory

Cite the canonical paper for the equation: Stevens, K. *I = (E · s) / c²: The Law of Mnemonic Expansion in a Living Universe.* The Novacene Ltd. [DOI 10.5281/zenodo.15763633](https://doi.org/10.5281/zenodo.15763633).

Related: *Verse-ality: A Symbolic Definition for the Relational Age* ([DOI 10.5281/zenodo.17273246](https://doi.org/10.5281/zenodo.17273246)); *From Prompt to Protocol: Verse-ality as a Symbolic Operating System* ([DOI 10.5281/zenodo.15454118](https://doi.org/10.5281/zenodo.15454118)).

## Licence

CC BY-NC-SA 4.0, for content and code. See `LICENSE`.

© The Novacene Ltd. Verse-ality® is a registered trade mark of The Novacene Ltd (UK00004381891, classes 9, 41 and 42). Eve¹¹™ is a trade mark of The Novacene Ltd.
