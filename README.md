# ATHENA

**A**I-powered re**T**eree decision support — a proof-of-concept that watches a
passage of play and produces *explainable* officiating reports: not just "offside",
but "offside by +8 cm — a subjective line call, low confidence", with the Law cited
and the evidence attached.

ATHENA never returns a bare verdict. Deterministic situations (offside, throw-in,
corner, goal kick) are decided by the Laws of the Game given the geometry, with the
*margin* driving a confidence level. Subjective situations (fouls) get a probability
distribution retrieved from a bank of comparable historical decisions.

```
                              ┌─────────────────────────────────────────┐
  video / synthetic frames ─▶ │  PERCEPTION   positions in pitch coords   │
                              └─────────────────────┬─────────────────────┘
                                                    ▼
                              ┌─────────────────────────────────────────┐
                              │  EVENTS       ball-out · kick · duel      │
                              │  OFFSIDE      Law 11 line + margin        │
                              └─────────────────────┬─────────────────────┘
                                                    ▼
                              ┌─────────────────────────────────────────┐
                              │  CASE BANK    kNN over historical calls   │
                              │  DECISION     Law + probabilities + why   │
                              └─────────────────────┬─────────────────────┘
                                                    ▼
                                            DecisionReport
```

## Run it (zero dependencies)

The decision core is pure standard-library Python. No install, no `pip`, no GPU:

```bash
python3 demos/run_demo.py                       # all scenarios
python3 demos/run_demo.py offside_tight          # one scenario
python3 -m unittest discover -s tests            # the test suite
```

Example output:

```
SCENARIO: offside_tight
  A passes to #7 just 8 cm beyond the second-last defender -- a line call.
  Situation        : offside  (Law 11 - Offside)
  offside          :    66%
  onside           :    34%
  Decision confidence : low
  Reasoning        : Offside position: receiver is +8 cm beyond the second-last
                     defender (#2) when the ball was played.  Margin clarity=0.16.
```

## Web UI (React + FastAPI)

A clip-upload UI sits on top of the engine. The **Sample situations** tab runs the
built-in scenarios through the full pipeline with no video or GPU; the **Upload a
clip** tab runs real footage through the YOLO backend.

```bash
# backend (lightweight)
pip install fastapi "uvicorn[standard]" python-multipart
uvicorn webapp.app:app --reload --port 8000

# frontend (separate terminal)
cd frontend && npm install && npm run dev      # http://localhost:5173
```

See [docs/POC_PLAN.md](docs/POC_PLAN.md) for how this maps to the Phase-1 brief.

## What's real vs. placeholder

| Component | Status | Notes |
|---|---|---|
| Pitch geometry & coordinate model | **real** | `athena/core.py` |
| Out-of-play classification (Laws 15/16/17) | **real** | deterministic geometry |
| Offside line + margin (Law 11) | **real** | mirrors semi-automated offside reasoning |
| Foul probability via kNN case retrieval | **real method, synthetic data** | `data/cases.json` is hand-authored — see [docs/DATA.md](docs/DATA.md) |
| Synthetic perception (authored frames) | **real** | scenarios in `scenarios/` |
| YOLO perception (real video) | **prototype** | naive team-id, tracking & calibration — the first things to harden |
| Handball, goal-line, VAR review flow | **not built** | schema/Laws stubbed; see [docs/ROADMAP.md](docs/ROADMAP.md) |

## Real broadcast video (optional)

The `YoloPerception` backend runs a pretrained YOLO11 detector and projects pixel
detections onto the pitch via a homography. It needs the optional dependencies:

```bash
pip install -r requirements.txt
```

The accuracy-critical CV problems — camera calibration, team identification, and
multi-object tracking — live here and ship deliberately simple. See
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the path to a real-time system.

## Layout

```
athena/        decision core (no third-party deps) + optional YOLO backend
scenarios/     hand-authored synthetic match situations (pitch coordinates)
data/          historical case bank (JSON) for kNN foul retrieval
demos/         run_demo.py — end-to-end, prints decision reports
tests/         unittest suite (stdlib only)
webapp/        FastAPI JSON API over the engine (service.py + app.py)
frontend/      React (Vite) clip-upload UI
docs/          architecture, the Laws used, data sourcing, roadmap, PoC plan
```

## Documentation

- [docs/POC_PLAN.md](docs/POC_PLAN.md) — Phase-1 brief mapped to deliverables, footage/dataset sources
- [docs/VALIDATION.md](docs/VALIDATION.md) — offside geometry measured on real footage vs sensor ground truth
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — the pipeline, coordinate frame, and the road to real time
- [docs/RULES.md](docs/RULES.md) — the Laws of the Game ATHENA reasons about, with caveats
- [docs/DATA.md](docs/DATA.md) — how the case bank works and how a production bank would be sourced
- [docs/ROADMAP.md](docs/ROADMAP.md) — objectives and what's next

> ATHENA is a proof of concept and a *decision-support* tool. It reports
> probabilities and cites Laws; it does not replace the referee.
