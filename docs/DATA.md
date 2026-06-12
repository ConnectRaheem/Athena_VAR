# The case bank: data sourcing

ATHENA's subjective calls (fouls, eventually handball) come from **case-based
reasoning**: compare the live situation to a bank of historical decisions and report
the distribution of their outcomes. This document covers what the bank is, how
retrieval works, and how a production bank would be sourced.

## What ships today

`data/cases.json` is a small, **hand-authored, synthetic** bank. It is *not* real
refereeing data — it exists to exercise the retrieval method and to document the
feature schema. Each case:

```json
{
  "id": "foul-006",
  "situation_type": "foul",
  "features": {"closing_speed": 7.0, "ball_proximity_m": 0.40, "separation_m": 1.20,
               "from_behind": 1, "studs_up": 0, "contact_zone": 3},
  "decision": "foul",
  "team_favored": "victim",
  "competition": "synthetic"
}
```

The top-level `meta` block in the file documents the schema and a glossary for every
feature key.

## How retrieval works (`athena/casebank.py`)

1. Filter the bank to cases of the same `situation_type` as the live event.
2. Compute a **weighted Euclidean distance** over the feature keys the case and the
   query *share*. Per-feature weights (`CaseBank.DEFAULT_WEIGHTS`) encode domain
   knowledge — e.g. ball proximity matters more than raw closing speed.
3. Take the `k` nearest, vote on the outcome label (closer cases weighted more), and
   derive a confidence from how strongly the neighbourhood agrees.

> **Shared-key contract.** Only feature keys present in *both* the query and a case
> affect the distance. The live challenge detector emits `closing_speed`,
> `ball_proximity_m`, and `separation_m`, so every foul case includes at least those.
> Descriptive keys like `from_behind` enrich the data and document intent but don't
> change retrieval until the perception layer can measure them.

This is a genuine, if simple, instance-based model. It can be swapped for a learned
classifier or a vector index over embeddings **without touching `decision.py`** — the
seam is the `Retrieval` object.

## Sourcing a production bank

A real bank pairs **situation features** with **adjudicated outcomes**:

- **Features** come from tracking/event data: optical-tracking vendors (positions at
  25 Hz), or derived from the perception layer here. Body-part and contact features
  need pose estimation or manual annotation.
- **Outcomes** are the ground truth: the on-field decision, plus any VAR
  intervention and the *final* call. Competition match reports and officiating bodies
  record these.

### Hard parts

- **Licensing.** Match footage, tracking data, and event feeds are typically
  proprietary. A deployment needs data-rights agreements; you cannot scrape this.
- **Label noise.** Refereeing decisions are themselves contested — the "ground truth"
  is the decision actually made, not necessarily the objectively correct one. Using
  post-VAR final decisions reduces (but doesn't remove) this.
- **Class balance & drift.** Fouls given vs. waved-on are imbalanced, and
  interpretation drifts season to season as directives change. The bank needs to be
  versioned by competition and era (`competition` field) and refreshed.
- **Bias.** A bank learns the historical *tendencies* of officials, including their
  biases. That is a feature for "what would typically be called" and a liability for
  "what is correct" — ATHENA frames its output as the former and reports confidence,
  never certainty.
