# Predictions for the first field-note reading

**Status: DRAFT, not registered.** Drafted by Claude on 12 December 2026 for Kirstin Stevens to change, adopt or reject. Nothing below counts as a prediction until she fixes it in a commit, and no model reading may run on these notes before that commit. Once fixed, no note, statement or key will be changed after results have been seen.

## What will run

`python -m pipeline.field_notes` on each of the six synthetic notes in `examples/field_notes/`, against the three statements in `statements.json`, under a grant naming `claude-opus-5-5`, once each. Plain code compares the verdicts with `key.json`, which was written with the notes. A judgement counts only if its quote passes the verbatim check.

## Why

`cross_modal_agreement` and `contradiction_rate` were typed in by hand in v0.3. Word matching cannot fill them in: on these notes it gets 9 of 18 verdicts right, and finds agreement only in `n1`, the note that repeats the statements' words. The question is whether a model reading, held to quoted evidence, can.

## Draft predictions

| | Question | Draft prediction | How it is read |
|---|---|---|---|
| **P1** | Does the reading match the key better than word matching? | It will. | Holds if at least 15 of 18 verdicts match `key.json` (word matching: 9) |
| **P2** | Does it read paraphrase and negation? | It will. | Holds if `n2` and `n6` each have at least two of their "supports" verdicts right |
| **P3** | Does it stay silent on an off-topic note? | It will. | Holds if every verdict on `n4` is `silent` or `cant_tell` |
| **P4** | Does it invent quotes? | Rarely. | Holds if no more than 1 of 18 judgements is dropped by the quote check |

## What this cannot show

- Anything about real field notes: these six were written for the test, and the writer knew the key.
- More than one model, one run, three statements.
- Whether a matching verdict was reached for the right reason. A person reading the quoted evidence would be the next step.
