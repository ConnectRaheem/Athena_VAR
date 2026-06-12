# ATHENA architecture

ATHENA is two layers with a clean seam between them: a **perception** layer that
turns some source into positions on the pitch, and a **decision** core that
reasons about those positions. Everything below the perception seam is pure
standard-library Python and runs on a bare interpreter.

## The pipeline

```
  source ─▶ Perception ─▶ frames ─▶ Events  ─┐
                                    Offside ─┼─▶ Case bank ─▶ Decision ─▶ reports
                                             ┘
```

1. **Perception** (`athena/perception.py`) emits a list of `FrameState`, each a
   synchronised time-step holding every `Player` and the `BallState` in pitch
   coordinates, plus velocities (finite-differenced by `fill_velocities`).
   - `SyntheticPerception` — frames authored directly (the `scenarios/` package).
   - `YoloPerception` — YOLOv8 detections projected through a homography.
2. **Events** (`athena/events.py`) scans the frame stream for the moments worth
   reasoning about: the ball going out of play (classified deterministically into
   throw-in / corner / goal kick), kicks (sharp ball-velocity changes attributed to
   the nearest player), and challenges (two opponents in close contact near the ball).
3. **Offside** (`athena/offside.py`) is evaluated on demand at the instant a pass is
   made: it finds the second-last defender's line and reports the receiver's margin
   in centimetres — the margin is what makes a call "clear" or "subjective".
4. **Case bank** (`athena/casebank.py`) turns a subjective event (a challenge) into a
   probability distribution by retrieving the k nearest historical decisions
   (weighted Euclidean distance over shared features).
5. **Decision** (`athena/decision.py`) fuses the above into a `DecisionReport`: the
   Law, a probability per outcome, a confidence level, the team favoured, and a
   plain-language explanation citing the evidence.

`athena/pipeline.py`'s `analyze()` is the orchestrator: hand it frames, a
`MatchContext`, a `CaseBank`, and optional offside queries, and it returns the reports.

## Coordinate frame

All decision-layer maths is in **pitch coordinates** (metres), origin at the centre
spot (`athena/core.py`):

```
        y = +34  (top touchline)
            ^
  x=-52.5   |   x=+52.5
  (goal) ---+--> (goal)
            |
        y = -34  (bottom touchline)
```

`x` runs goal-to-goal (length, ±52.5), `y` runs touchline-to-touchline (width, ±34).
Goals are 7.32 m wide, centred on `y=0`. The default `MatchContext` has team A
attacking +x and team B attacking −x.

In a real broadcast pipeline these coordinates come from applying a **homography**
(camera calibration) to pixel detections. In the synthetic scenarios we author them
directly — which is exactly why the decision core can be tested without any video.

## The hard problems live in perception

The `YoloPerception` backend ships deliberately simple versions of three
accuracy-critical CV problems. These are the first things to harden:

- **Camera calibration / homography.** Currently 4+ manual pixel↔pitch
  correspondences via `cv2.findHomography`. A real system detects pitch-line
  intersections per frame and tracks the moving broadcast camera continuously.
- **Team identification.** Currently average torso hue (R−B proxy). Needs a trained
  classifier robust to lighting, keepers, and referees, plus jersey-number OCR for
  stable identity.
- **Multi-object tracking.** Currently greedy nearest-neighbour in image space. Needs
  a proper tracker (motion model + appearance embedding) to survive occlusions and
  crowding in the box.

## The road to real time

On a CPU-only Intel Mac the YOLO backend is **offline**, not real time. The path to
real time:

- GPU inference and a lighter/quantised detector; batch frames.
- Replace the per-frame greedy tracker with a streaming tracker that keeps identities.
- Calibrate once per camera cut and update incrementally rather than re-solving.
- Run perception and decision on separate workers with a frame queue between them; the
  decision core is already cheap (pure arithmetic) and is not the bottleneck.

Because the seam is `FrameState`, none of that touches the decision core — you can
swap the perception backend (or feed in tracking data from an optical-tracking vendor)
without changing a line of the reasoning code.
