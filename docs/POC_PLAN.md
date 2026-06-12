# ATHENA — Phase 1 proof-of-concept plan

This maps the client's six starting tasks to concrete deliverables in this repo,
states honestly what is done vs. what needs licensed data or heavier compute, and
explains the model choices. The goal of Phase 1 is to **prove the concept is
technically possible**, not to ship the full system.

## Status against the brief

| # | Client task | Status | Where |
|---|---|---|---|
| 1 | Find suitable match video footage | **needs data** — pointers below; UI accepts any clip you supply | `webapp/` upload |
| 2 | Define the relevant football rules | **done** | [`athena/rules.py`](../athena/rules.py), [RULES.md](RULES.md) |
| 3 | Find historical clips with known decisions | **needs data** — dataset pointers below | [DATA.md](DATA.md) |
| 4 | Label examples (foul/no_foul/corner/offside…) | **schema + labeled cases done** (synthetic) | [`data/cases.json`](../data/cases.json) |
| 5 | Train/prepare a basic CV/ML model | **done (pretrained + kNN)** — rationale below | [`athena/perception.py`](../athena/perception.py), [`athena/casebank.py`](../athena/casebank.py) |
| 6 | Demo: clip → situation → decision-support output | **done** — CLI + web UI | `demos/run_demo.py`, `webapp/` + `frontend/` |

The demo already emits exactly the format the brief asked for:

```
Possible foul        : 72%
No foul              : 28%
Decision confidence  : medium
Similar historical situations found : 3
```

## The model choice (#5): why pretrained + kNN, not "train from scratch"

For a proof-of-concept, training a detector from scratch is the wrong use of time
and data — it needs thousands of labelled frames and a GPU before it detects a
single ball. The technically-sound PoC path, which this repo takes, is two
lightweight models behind a clean seam:

1. **Detection — pretrained YOLO11** (`person` + `sports ball` classes). No
   training required; it already detects players and the ball out of the box.
   `YoloPerception` projects those pixel detections onto the pitch via a
   homography. *This is the "detect players and the ball" step from the brief's
   example.*
2. **Decision — k-nearest-neighbour over a labelled case bank.** A genuine
   instance-based ML model: featurise the situation, retrieve the most similar
   historical decisions, report the outcome distribution + a confidence from how
   much they agree. *This is the "foul 72% / similar situations: 3" step.*

Both are swappable without touching the decision layer — YOLO11 → a fine-tuned
detector, kNN → a trained classifier or an embedding index — once real labelled
data exists. That is the "expand step by step" path the brief describes.

## Footage & historical decisions (#1, #3) — what I can and can't do

I **cannot** download broadcast match footage or a clean "referee decisions"
dataset: that material is copyrighted/licensed and there is no open, scrape-able
corpus of refereeing outcomes. What I can do is point at the right, legitimate
sources and make the UI accept whatever clips you license or record:

- **SoccerNet** (soccer-net.org) — the standard academic football-video dataset.
  *SoccerNet-v2 action spotting* labels events including throw-in, corner,
  kick-off, goal, and more across full broadcast matches; *SoccerNet-Tracking*
  and *-GameState* give player/ball tracking. Free for research with a signed
  agreement.
- **DFL / Bundesliga Data Shootout** (Kaggle) — labelled event clips with
  `play` / `throw-in` / `challenge` annotations; directly useful for the
  foul/challenge and restart labels.
- **Roboflow Universe** — community football player/ball detection datasets in
  YOLO format (e.g. *football-players-detection*), free, good for fine-tuning the
  detector later.
- **Your own / client-supplied clips** — the upload UI runs on any short mp4/mov.
  This is the simplest way to demo on footage you already have the rights to.

Licensing, label noise, and bias are real concerns for a production bank — see
[DATA.md](DATA.md). For Phase 1, the synthetic case bank proves the retrieval
method end-to-end; the next phase swaps in licensed, labelled real cases.

## Running the prototype

**Engine + CLI demo (zero dependencies):**

```bash
python3 demos/run_demo.py
python3 -m unittest discover -s tests
```

**Web UI (React + FastAPI):**

```bash
# backend (lightweight deps)
pip install fastapi "uvicorn[standard]" python-multipart
uvicorn webapp.app:app --reload --port 8000

# frontend (separate terminal)
cd frontend && npm install && npm run dev      # http://localhost:5173
```

The UI's **Sample situations** tab runs the built-in scenarios through the full
pipeline with no video or GPU — use it to demo the decision output immediately.
The **Upload a clip** tab runs real video; install the CV stack first
(`pip install -r requirements.txt`) — expect offline/slow processing on CPU.

## Next steps (Phase 2+)

See [ROADMAP.md](ROADMAP.md). In priority order for moving past the PoC:
harden perception (calibration, team-id, tracking); auto-derive the offside
pass-moment from detected kicks so the clip path covers offside; wire the
handball detector; and replace the synthetic case bank with licensed, labelled
real decisions.
