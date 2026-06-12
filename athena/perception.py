"""Perception layer: turn a source into a stream of FrameState in pitch coords.

Two backends:

  * SyntheticPerception  -- frames authored directly in pitch coordinates. Used
    by the zero-dependency demo and the tests.
  * YoloPerception       -- runs a pretrained detector (YOLOv8: 'person' +
    'sports ball') on a real broadcast clip, projects pixel detections onto the
    pitch via a homography, does naive team assignment + tracking. Requires
    `pip install -r requirements.txt`. On a CPU-only Intel Mac this is OFFLINE,
    not real time -- see docs/ARCHITECTURE.md for the path to real-time.

The hard, accuracy-critical CV problems live here: camera calibration
(homography), team identification, and multi-object tracking. The YOLO backend
ships deliberately simple versions of each; they are the first things to harden.
"""

from __future__ import annotations

from .core import FrameState, Player, BallState, Vec2, dist, on_pitch


def dedupe_players(players: list, min_sep: float = 0.7) -> list:
    """Drop near-duplicate detections of the same person.

    Detectors often emit two boxes for one player; after projection both feet
    land on (almost) the same pitch spot. A duplicate is fatal to the offside
    line: it can become the "second-last defender" (measured on real footage:
    a single duplicate moved the line by 3.4 m). Keep the first of any pair
    closer than min_sep metres.
    """
    kept: list = []
    for p in players:
        if all(dist(p.pos, q.pos) >= min_sep for q in kept):
            kept.append(p)
    return kept


def fill_velocities(frames: list, max_player_speed: float = 12.0,
                    max_ball_speed: float = 45.0) -> None:
    """Finite-difference velocities in place (players and ball).

    Speeds are clamped to physical maxima (top sprint ~12 m/s, hardest shot
    ~45 m/s): detection jitter and identity switches otherwise produce
    impossible velocities that poison every downstream feature (closing
    speeds of 60 m/s made the case-bank retrieval meaningless on real video).
    """
    def _clamp(v, vmax):
        n = v.norm()
        return v.scale(vmax / n) if n > vmax else v

    for i in range(1, len(frames)):
        dt = max(frames[i].t - frames[i - 1].t, 1e-6)
        prev_by_id = {p.pid: p for p in frames[i - 1].players}
        for p in frames[i].players:
            q = prev_by_id.get(p.pid)
            if q is not None:
                p.vel = _clamp((p.pos - q.pos).scale(1.0 / dt), max_player_speed)
        frames[i].ball.vel = _clamp(
            (frames[i].ball.pos - frames[i - 1].ball.pos).scale(1.0 / dt),
            max_ball_speed)


class SyntheticPerception:
    def __init__(self, frames: list):
        self._frames = frames

    def frames(self) -> list:
        return self._frames


class YoloPerception:
    """Real-video backend. Imports heavy deps lazily so the core stays light."""

    def __init__(self, video_path: str, homography=None, model_name: str = "yolov8n.pt",
                 conf: float = 0.25, max_frames: int | None = None,
                 ball_conf: float = 0.10, imgsz: int = 960, stride: int = 1):
        self.video_path = video_path
        self.homography = homography      # 3x3 list-of-lists pixel->pitch, or None
        self.model_name = model_name
        self.conf = conf                  # person threshold
        self.ball_conf = ball_conf        # the ball is tiny -> lower threshold
        self.imgsz = imgsz                # larger inference size helps small objects
        self.max_frames = max_frames      # SOURCE frames to read (not processed count)
        self.stride = max(1, stride)      # run detection every Nth source frame

    @staticmethod
    def homography_from_points(pixel_pts, pitch_pts):
        """4+ pixel<->pitch correspondences -> 3x3 homography (needs numpy/cv2)."""
        import numpy as np
        import cv2
        H, _ = cv2.findHomography(np.array(pixel_pts, dtype="float32"),
                                  np.array(pitch_pts, dtype="float32"))
        return H

    def _project(self, px, py):
        if self.homography is None:
            # No calibration: fall back to raw pixels (geometry will be wrong;
            # only useful for a detection-overlay smoke test).
            return Vec2(px, py)
        import numpy as np
        v = np.array([px, py, 1.0])
        w = np.array(self.homography) @ v
        return Vec2(float(w[0] / w[2]), float(w[1] / w[2]))

    def frames(self) -> list:
        import cv2
        from ultralytics import YOLO

        model = YOLO(self.model_name)
        cap = cv2.VideoCapture(self.video_path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0

        out_frames: list = []
        idx = 0
        last_ball_pos = Vec2(0.0, 0.0)

        while True:
            ok, frame = cap.read()
            if not ok or (self.max_frames and idx >= self.max_frames):
                break
            if idx % self.stride:        # sample every Nth source frame
                idx += 1
                continue
            # Run at the lower (ball) threshold, then apply the stricter person
            # threshold ourselves -- one inference pass, two confidence gates.
            res = model.predict(frame, classes=[0, 32],
                                conf=min(self.conf, self.ball_conf),
                                imgsz=self.imgsz, verbose=False)[0]
            ball, best_ball_conf = None, 0.0

            # Person candidates first: the on-pitch bounds check removes most
            # crowd (their projections land far outside the pitch), and a
            # box-height sanity check removes the rest. A fitted homography is
            # NOT a physically-consistent camera -- pixels can wrap to bogus
            # on-pitch coordinates -- but a wrapped crowd box betrays itself by
            # its size: it is far larger or smaller than the real players'
            # boxes. (2 m slack keeps throw-in takers; substitutes warming up
            # on the apron project further out and stay excluded.)
            candidates = []
            for box in res.boxes:
                cls = int(box.cls[0])
                box_conf = float(box.conf[0])
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                if cls == 0 and box_conf >= self.conf:  # person
                    foot = self._project((x1 + x2) / 2.0, y2)
                    if self.homography is not None and (
                            not on_pitch(foot, slack=2.0)
                            or not self._on_grass(frame, (x1 + x2) / 2.0, y2)):
                        continue
                    candidates.append((foot, y2 - y1, (x1, y1, x2, y2)))
                elif cls == 32 and box_conf >= max(self.ball_conf, best_ball_conf):
                    centre = self._project((x1 + x2) / 2.0, (y1 + y2) / 2.0)
                    # Generous slack: balls legitimately cross the lines (throw-
                    # ins, goal kicks) but a "ball" in the stands is a false hit.
                    if self.homography is not None and (
                            not on_pitch(centre, slack=5.0)
                            or not self._on_grass(frame, (x1 + x2) / 2.0, (y1 + y2) / 2.0)):
                        continue
                    ball = BallState(pos=centre,
                                     box=(int(x1), int(y1), int(x2), int(y2)))
                    best_ball_conf = box_conf

            heights = sorted(h for _, h, _ in candidates)
            med_h = heights[len(heights) // 2] if heights else 0.0
            players, pid = [], 0
            for foot, h, (x1, y1, x2, y2) in candidates:
                if self.homography is not None and med_h > 0 and \
                        not (0.45 * med_h <= h <= 2.2 * med_h):
                    continue
                team = self._team_of(frame, x1, y1, x2, y2)
                players.append(Player(pid=pid, team=team, pos=foot,
                                      box=(int(x1), int(y1), int(x2), int(y2))))
                pid += 1
            if ball is None:
                # Not seen this frame: carry the last known position (a fake
                # jump to a default point would register as a phantom kick).
                ball = BallState(pos=last_ball_pos)
            else:
                last_ball_pos = ball.pos
            # Duplicate boxes on one player corrupt the offside line; dedupe in
            # pitch metres when calibrated, else in pixels (~half a body width).
            players = dedupe_players(players,
                                     min_sep=0.7 if self.homography is not None else 12.0)
            out_frames.append(FrameState(t=idx / fps, frame_idx=idx,
                                        players=players, ball=ball))
            idx += 1
        cap.release()

        out_frames = self._track(out_frames)
        fill_velocities(out_frames)
        return out_frames

    # --- naive helpers (first things to replace with real models) -----------

    @staticmethod
    def _on_grass(frame, fx, fy, half: int = 6) -> bool:
        """Is the area at/under this foot point green pitch surface?

        Field segmentation, the classic guard against detections in the
        stands: a fitted homography can map crowd pixels INTO the pitch (its
        validity degrades far from the calibration points), but the crowd
        does not stand on floodlit grass. Samples a small patch and requires
        a green-dominant share of pixels.
        """
        import numpy as np
        h, w = frame.shape[:2]
        x0, x1 = max(0, int(fx) - half), min(w, int(fx) + half)
        y0, y1 = max(0, int(fy) - half), min(h, int(fy) + half + 4)
        patch = frame[y0:y1, x0:x1]
        if patch.size == 0:
            return False
        b = patch[:, :, 0].astype(int)
        g = patch[:, :, 1].astype(int)
        r = patch[:, :, 2].astype(int)
        green = (g > 60) & (g > r + 10) & (g > b + 10)
        return float(np.mean(green)) >= 0.25

    @staticmethod
    def _team_of(frame, x1, y1, x2, y2) -> str:
        """Crude team id by average torso hue. Replace with a trained classifier."""
        import numpy as np
        h, w = frame.shape[:2]
        cx1, cx2 = int(max(0, x1)), int(min(w, x2))
        cy1 = int(max(0, y1 + 0.2 * (y2 - y1)))
        cy2 = int(min(h, y1 + 0.5 * (y2 - y1)))
        crop = frame[cy1:cy2, cx1:cx2]
        if crop.size == 0:
            return "A"
        hue = float(np.mean(crop[:, :, 2]) - np.mean(crop[:, :, 0]))  # R-B proxy (BGR)
        return "A" if hue >= 0 else "B"

    @staticmethod
    def _track(frames: list, max_assoc: float = 60.0) -> list:
        """Greedy nearest-neighbour id assignment across frames (image-space px)."""
        if not frames:
            return frames
        for i in range(1, len(frames)):
            prev, cur = frames[i - 1].players, frames[i].players
            used = set()
            for p in cur:
                best, bestd = None, max_assoc
                for q in prev:
                    if q.pid in used:
                        continue
                    d = (p.pos - q.pos).norm()
                    if d < bestd:
                        best, bestd = q, d
                if best is not None:
                    p.pid = best.pid
                    used.add(best.pid)
        return frames
