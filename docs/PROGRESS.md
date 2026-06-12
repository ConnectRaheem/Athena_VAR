# ATHENA — Phase-1 progress summary

*As of 2026-06-10. Companion docs: [POC_PLAN.md](POC_PLAN.md) (brief mapping),
[VALIDATION.md](VALIDATION.md) (measured accuracy), [ROADMAP.md](ROADMAP.md) (next).*

## 1. Decision engine (pure Python, zero dependencies)

The core that reasons about match situations — runs on a bare Python 3.9
interpreter, no installs:

- **Pitch geometry & data model** (`athena/core.py`) — IFAB-standard pitch,
  centre-origin metric coordinates, players/ball/frame structures.
- **Laws of the Game** (`athena/rules.py`, [RULES.md](RULES.md)) — machine-readable
  summaries of Laws 11, 12, 15, 16, 17 so every report cites its Law.
- **Event detection** (`athena/events.py`) — ball out of play (throw-in / corner /
  goal kick by deterministic geometry), kicks (ball-velocity spikes), challenges
  (opponents in close contact near the ball).
- **Offside** (`athena/offside.py`) — second-last-defender line at the moment the
  ball is played, with the margin in cm driving a clarity/confidence score.
- **Historical case bank** (`athena/casebank.py`, `data/cases.json`) — kNN
  retrieval over labelled past decisions; subjective calls (fouls) get a
  probability distribution, never a verdict. 16 synthetic cases document the
  schema; production data sourcing analysed in [DATA.md](DATA.md).
- **Decision reports** (`athena/decision.py`) — situation, Law, probabilities,
  confidence, team favoured, explanation, evidence.
- **Pipeline** (`athena/pipeline.py`) — `analyze()` orchestrates everything;
  `auto_offside=True` turns every detected kick into a Law-11 check (per-team
  debounce).
- **8 synthetic scenarios** (`scenarios/`), **CLI demo** (`demos/run_demo.py`),
  **35 unit tests** (stdlib unittest, all passing).

## 2. Real-video perception

- **YOLOv8 backend** (`athena/perception.py`) — pretrained detector (person +
  sports ball), homography projection to pitch metres, duplicate-box
  suppression (`dedupe_players`), naive team-id and tracking (flagged as the
  components to harden).
- **Environment** — heavy CV stack in `.venv` with Intel-Mac pins documented in
  `requirements.txt` (torch 2.2.2 → numpy<2 → opencv 4.10).

## 3. Licensed real footage + measured validation

- **Footage**: 30 s of Tromsø IL vs Strømsgodset from the **Simula Alfheim
  research dataset** (`data/clips/`, attribution + citation in its README).
  Chosen because it ships ZXY **sensor ground truth** for player positions.
  (Pirated broadcast uploads were explicitly avoided; Wikimedia was unreachable
  from this network.)
- **Auto-calibration**: camera homography solved by RANSAC-matching YOLO
  detections to sensor positions — no hand-picked landmarks. Inlier RMS 0.42 m.
- **Measured results** ([VALIDATION.md](VALIDATION.md)):
  - per-player position error 0–60 cm;
  - offside (second-last-defender) line within **0.56 m** of ground truth —
    after fixing a real bug this validation caught (a duplicate detection box
    shifted the line by 3.4 m);
  - 300 frames in 48 s on CPU.
- **Honest gaps documented**: colour-based team-id can't separate these kits
  (blocks definitive offside verdicts), the ball is too small for YOLOv8-nano
  at this distance (blocks automatic kick moments), and those two together make
  the foul detector over-fire on real video. Perception, not decision logic,
  is the bottleneck — with numbers to prove it.

## 4. Web application (React + FastAPI)

- **Backend** (`webapp/`) — JSON API over the engine: sample scenarios, clip
  upload/analysis, one-click bundled sample, calibration solve. Serves the
  built frontend as a single process.
- **Frontend** (`frontend/`, Vite + React 18) — dark VAR-style UI per the
  agreed mockup:
  - big OFFSIDE/ONSIDE/FOUL verdict banner with frame/player counts;
  - **annotated analysis frame** rendered server-side: detection boxes, dashed
    yellow offside line (pitch line projected back into the image), red box +
    label on the judged player;
  - side panels: confidence %, historical-case count, AI explanation;
  - SVG pitch view for the synthetic sample scenarios.
- **Click-to-calibrate** — upload once (token, 2 h TTL), click 4+ named pitch
  landmarks on the first frame (catalogue of 24), solve, analyse. Verified:
  clicks with ±2 px noise reproduce the reference calibration to ~23 cm on the
  defender line. Uncalibrated clips run detection-only with a clear notice
  instead of fabricating pixel-space verdicts.

## 5. Client-brief status (the six Phase-1 tasks)

| # | Task | Status |
|---|---|---|
| 1 | Find match footage | ✅ licensed research clip bundled; legitimate sources listed in [POC_PLAN.md](POC_PLAN.md) |
| 2 | Define the rules | ✅ `rules.py` + RULES.md |
| 3 | Historical decisions | ◑ method proven on synthetic bank; real data needs licensing (DATA.md) |
| 4 | Label examples | ✅ schema + labelled cases |
| 5 | Basic CV/ML model | ✅ pretrained YOLOv8 + kNN case model |
| 6 | Demo with decision-support output | ✅ CLI + web UI, exact format requested |

## 6. Next (Phase 2 priorities)

1. **Trained team-id classifier** — unblocks definitive offside verdicts.
2. **Ball detection/tracking** — unblocks automatic kick moments and restarts.
3. Real, licensed case-bank data; automatic pitch-line calibration; tracking
   robustness. Full list in [ROADMAP.md](ROADMAP.md).

## Run it

```bash
python3 demos/run_demo.py                      # engine demo, zero deps
python3 -m unittest discover -s tests          # 35 tests
.venv/bin/uvicorn webapp.app:app --port 8000   # web UI at http://localhost:8000
```
