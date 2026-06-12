# Real-footage validation: offside geometry on the Alfheim clip

**Date:** 2026-06-10. **Footage:** `data/clips/alfheim_cam0_30s.mp4` — 30 s of
Tromsø IL vs Strømsgodset (2013-11-03, first half, 18:01:14+), camera 0 of the
[Simula Alfheim research dataset](https://datasets.simula.no/alfheim/), which
also provides **ZXY sensor ground truth**: pitch positions for every Tromsø
player at 20 Hz. That ground truth is what makes this a *measurement*, not a
demo.

## Method

1. **Detection.** Pretrained YOLOv8-nano, `person` class, on 1280×960 frames
   (~0.12 s/frame on a CPU-only Intel Mac).
2. **Calibration — automatic, no hand-picked landmarks.** RANSAC over candidate
   assignments between YOLO foot points (pixels) and ZXY positions (metres) at
   the synchronized timestamp 18:01:14. 150k random 4-point hypotheses,
   `cv2.getPerspectiveTransform` each, scored by greedy nearest-neighbour
   matching under a 2.5 m gate. (Hand-picking pitch landmarks was tried first
   and abandoned: this camera's unusual angle + floodlight glare made eyeballed
   correspondences unreliable — the auto-fit also *disproved* two of the three
   landmark guesses.) Result saved to `data/clips/alfheim_cam0_homography.json`.
3. **Evaluation.** Project detections to pitch metres, compare per-player
   positions and the Law-11 second-last-defender line against ZXY.

## Results

| Quantity | Result |
|---|---|
| Calibration fit | 7/8 detections matched ground truth, **inlier RMS 0.42 m** |
| Per-player position error (matched players) | **0–60 cm** |
| Players detected | 6–8 of 10 on-pitch (occlusion, image edges) |
| Second-last-defender line, raw detections | off by **3.42 m** — a duplicate YOLO box on one player became the "second-last defender" |
| Second-last-defender line, after `dedupe_players()` | off by **0.56 m** |
| Pipeline throughput | 300 frames in 48 s (CPU) |

The duplicate-box failure directly motivated `athena.perception.dedupe_players`
(now always applied in the YOLO backend, unit-tested): one spurious box moved
the offside line by 3.4 m; suppressing same-spot detections brought it to 56 cm.

## What this validates

- The **offside mechanism end-to-end on real video**: detection → homography →
  pitch metres → defender line, with the line accurate to ~0.5 m against an
  independent sensor system. For context, FIFA's semi-automated offside uses
  dedicated multi-camera tracking to reach centimetre accuracy; ~0.5 m from one
  pretrained detector and a single camera is the expected PoC gap, and the
  margin/clarity model in `athena/offside.py` is designed to report exactly
  that uncertainty.

## What this exposes (the honest part)

1. **Team identification is the blocker for a full offside verdict.** The
   colour-heuristic classifier put every detection on one team (white kits,
   R−B proxy), so there was "no attacker to evaluate" — and at this moment
   camera 0 genuinely shows mostly Tromsø players. A real offside call needs
   the trained team classifier from the roadmap.
2. **The ball is not detected** at this resolution/viewing distance by
   YOLOv8-nano, so kick moments (which trigger `auto_offside`) never fire on
   this clip. Production systems use dedicated ball-tracking models; an interim
   step is a higher-resolution crop-and-zoom pass around motion.
3. **Without team-id and ball fixes, the challenge detector over-fires** on
   real footage (player-vs-player proximity with unstable team labels →
   spurious "foul" reports). The decision layer behaves correctly given its
   inputs; the inputs are the problem. Perception quality, not decision logic,
   is the bottleneck — as predicted in [ARCHITECTURE.md](ARCHITECTURE.md).

## Updates since this measurement (2026-06-12)

The gaps above drove the next round of perception work; the measurement itself
(0.42 m calibration, 0.56 m line) still stands. Since then:

- **Detector upgraded to YOLO11** (nano for the per-frame pass, small for the
  displayed analysis frame): 13–16 players boxed per frame vs 6–8, and the
  **ball is now detected** at this distance — kick moments fire, so offside is
  evaluated at real "ball played" instants instead of being skipped.
- **Off-pitch filtering**: detections must project onto the pitch (2 m slack;
  5 m for the ball) AND stand on green turf (field segmentation). This removes
  crowd/apron people — including ones a fitted homography wraps into seemingly
  valid pitch coordinates, which no projective test can catch.
- **Velocity clamps** (12 m/s players, 45 m/s ball) keep detection jitter from
  poisoning case-bank features, and a **kNN comparability gate** reports
  "inconclusive" instead of fake-confident foul calls when nothing in the bank
  is genuinely similar.
- **Law-11 honesty gate**: auto-offside requires ≥4 visible defenders — with
  the line out of frame, no call is made rather than a confidently wrong one.

## Reproduce

```bash
# venv with the CV stack (see requirements.txt pins for Intel macOS)
.venv/bin/python - <<'EOF'
import json
from webapp import service
H = json.load(open("data/clips/alfheim_cam0_homography.json"))["homography"]
out = service.analyze_clip("data/clips/alfheim_cam0_30s.mp4", homography=H, max_frames=300)
print(len(out["reports"]), "reports")
EOF
```

Or upload the clip in the web UI and paste the homography JSON.
