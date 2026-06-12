# ATHENA roadmap

The numbered objectives below are the through-line referenced across the source.
Status reflects the current proof-of-concept.

| # | Objective | Status |
|---|---|---|
| 1 | Pitch model & coordinate frame | **done** — `athena/core.py` |
| 2 | Perception → pitch-coordinate frames | **two backends** — synthetic (done); YOLO (prototype) |
| 3 | Event detection (out-of-play, kicks, duels) | **done** — `athena/events.py` |
| 4 | Historical case bank + kNN retrieval | **method done, data synthetic** — `athena/casebank.py`, [DATA.md](DATA.md) |
| 5 | Offside line + margin (Law 11) | **done** — `athena/offside.py` |
| 6 | End-to-end orchestration → reports | **done** — `athena/pipeline.py`, `demos/run_demo.py` |

## Next

**Harden perception (the accuracy bottleneck).** See [ARCHITECTURE.md](ARCHITECTURE.md):
- Robust homography from auto-detected pitch lines, tracked across camera motion.
- A trained team-id classifier (+ keeper/referee handling, jersey-number OCR).
- A real multi-object tracker that survives occlusion and crowding.

**Wire up handball.** The Law summary (`rules.py`), feature weights, and case-bank
entries already exist; what's missing is a detector that emits a `handball` event
(arm position vs. body, ball-to-arm distance) and a `report_for_handball` in
`decision.py`. The case-bank seam already supports it.

**Goal-line decisions.** Out-of-play currently *flags* a ball between the posts as a
`goal` but does not adjudicate it. A goal-line module would mirror the offside margin
approach (did the whole ball cross the line? with what clarity?).

**Active play for offside.** Law 11 penalises offside position only when the player is
*involved in active play*. Today ATHENA judges position only; involvement
(interfering with play/an opponent, gaining an advantage) is the next layer.

**Real case data.** Replace the synthetic bank with sourced, licensed, version-tagged
historical decisions — and consider swapping kNN for a learned classifier or an
embedding index behind the same `Retrieval` seam.

**Temporal review / VAR flow.** A review mode that re-runs a clip around an incident,
surfaces the key frame, and presents the report the way a VAR booth would consume it.
