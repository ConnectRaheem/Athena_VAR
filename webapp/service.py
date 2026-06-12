"""Bridge between the ATHENA engine and the web UI.

Deliberately free of any web-framework or heavy-CV imports at module load, so it
can be imported and unit-tested on a bare interpreter. The YOLO video backend is
imported lazily, only when a real clip is actually analysed.
"""

from __future__ import annotations

import os
import tempfile
import uuid

from athena import CaseBank, MatchContext, analyze
from athena.perception import fill_velocities
from scenarios import all_scenarios

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASES_PATH = os.path.join(ROOT, "data", "cases.json")

# Default cap so an uploaded clip can't run unbounded on a CPU box.
# 1500 source frames = 50 s at 30 fps; with auto-striding (every 2nd-4th frame
# is detected) that analyses in ~1.5-2 min on CPU.
DEFAULT_MAX_FRAMES = 1500
TARGET_PROCESSED_FRAMES = 450

# Detector weights live beside the sample clip; bare names would make
# ultralytics re-download them into whatever the working directory is.
# YOLO11 (same ultralytics API as v8, newer architecture): on the test frame it
# finds 16 players where v8s found 11, and detects the ball far more reliably.
PIPELINE_MODEL = os.path.join(ROOT, "data", "clips", "yolo11n.pt")
ANNOTATE_MODEL = os.path.join(ROOT, "data", "clips", "yolo11s.pt")


def load_bank() -> CaseBank:
    return CaseBank.load(CASES_PATH)


def report_to_dict(rep) -> dict:
    """A DecisionReport as a template/JSON-friendly dict, probabilities sorted."""
    probs = sorted(rep.probabilities.items(), key=lambda kv: -kv[1])
    return {
        "situation": rep.situation,
        "law": rep.law,
        "probabilities": [{"label": k, "pct": float(v)} for k, v in probs],
        "confidence": rep.confidence,
        "team_favored": rep.team_favored,
        "n_similar": rep.n_similar,
        "explanation": rep.explanation,
        "evidence": rep.evidence,
        "frame_idx": rep.frame_idx,
    }


def list_samples() -> list:
    """Sample scenarios available in the UI (name + description + expectation)."""
    return [
        {"name": s.name, "description": s.description, "expect": s.expect}
        for s in all_scenarios()
    ]


def analyze_sample(name: str, bank: CaseBank | None = None) -> dict:
    """Run one named synthetic scenario through the full pipeline."""
    bank = bank or load_bank()
    ctx = MatchContext()
    scenario = next((s for s in all_scenarios() if s.name == name), None)
    if scenario is None:
        raise KeyError(name)

    fill_velocities(scenario.frames)
    reports = analyze(scenario.frames, ctx, bank, queries=scenario.queries)

    # Snapshot for the UI's 2-D pitch rendering: the queried frame for offside
    # scenarios (with the defender line), else the first frame.
    line_x, receiver_pid, offside_flag = None, None, None
    key = scenario.frames[0]
    for q in scenario.queries:
        if q.get("type") == "offside":
            key = next((f for f in scenario.frames
                        if f.frame_idx == q["frame_idx"]), key)
            team = q["attacking_team"]
            sign = ctx.attacking_sign(team)
            defenders = sorted((p for p in key.players if p.team != team),
                               key=lambda d: sign * d.pos.x, reverse=True)
            if len(defenders) >= 2:
                line_x = defenders[1].pos.x
            off_rep = next((r for r in reports if r.situation == "offside"), None)
            if off_rep is not None:
                receiver_pid = off_rep.evidence.get("receiver_pid")
                offside_flag = off_rep.probabilities.get("offside", 0) >= 50
            break

    result = {
        "title": scenario.name,
        "subtitle": scenario.description,
        "expect": scenario.expect,
        "source": "synthetic scenario",
        "reports": [report_to_dict(r) for r in reports],
        "frame_image": None,
        "snapshot": _frame_snapshot(key, line_x, receiver_pid, offside_flag),
        "players_detected": len(key.players),
        "frame_idx": key.frame_idx,
        "total_frames": len(scenario.frames),
        "notice": None,
    }
    _verdict_summary(result, headline_situations=("offside", "foul"))
    return result


def _verdict_summary(result: dict, headline_situations=("offside",),
                     headline: dict | None = None) -> None:
    """Attach verdict banner fields derived from the reports (in place).

    headline: pass the chosen primary report explicitly; otherwise the first
    report matching headline_situations wins, falling back to the first report.
    verdict = the headline's most probable label, or "inconclusive" on a tie.
    """
    reports = result["reports"]
    if headline is None:
        headline = next((r for r in reports if r["situation"] in headline_situations),
                        reports[0] if reports else None)
    if headline is None:
        result.update(verdict=None, confidence_pct=None,
                      confidence_label=None, n_similar=0, explanation=None)
        return
    probs = headline["probabilities"]
    top = probs[0]
    tied = len(probs) > 1 and probs[1]["pct"] == top["pct"]
    result.update(
        verdict="inconclusive" if tied else top["label"],
        confidence_pct=round(top["pct"]),
        confidence_label=headline["confidence"],
        n_similar=headline["n_similar"],
        explanation=headline["explanation"],
    )


def _frame_snapshot(frame, line_x=None, receiver_pid=None, offside=None) -> dict:
    """Player/ball positions of one frame for the UI's 2-D pitch rendering."""
    return {
        "players": [{"pid": p.pid, "team": p.team,
                     "x": round(p.pos.x, 2), "y": round(p.pos.y, 2)}
                    for p in frame.players],
        "ball": {"x": round(frame.ball.pos.x, 2), "y": round(frame.ball.pos.y, 2)},
        "line_x": None if line_x is None else round(line_x, 2),
        "receiver_pid": receiver_pid,
        "offside": offside,
        "frame_idx": frame.frame_idx,
    }


def _on_pitch(p, slack: float = 1.0) -> bool:
    return abs(p.pos.x) <= 52.5 + slack and abs(p.pos.y) <= 34.0 + slack


def _primary_report(reports: list, frames: list | None = None):
    """The most decision-worthy DETECTED situation, or None.

    ATHENA never manufactures a situation: if the clip contains no recognised
    moment, there is no verdict. Ranking among detected ones:
      1. offside checks (triggered by a real detected kick),
      2. challenges with genuine historical precedent,
      3. out-of-play restarts,
      4. inconclusive challenges (duel seen, no comparable precedent).
    Ties are broken by how many players are in view at that moment -- a kick
    with two players visible is a worse showcase of the same situation type
    than one with the full defensive line in frame.
    """
    counts = {f.frame_idx: len(f.players) for f in (frames or [])}

    def rank(r):
        if r.situation == "offside":
            base = 0
        elif r.situation == "foul" and r.n_similar > 0:
            base = 1
        elif r.situation in ("throw_in", "corner", "goal_kick"):
            base = 2
        else:
            base = 3
        return (base, -counts.get(r.frame_idx, 0))

    return min(reports, key=rank) if reports else None


def _draw_offside_line(img, Hinv, line_x, y_lo: float = -34.0,
                       y_hi: float = 34.0) -> None:
    """Dashed broadcast-style line at pitch x = line_x, spanning y_lo..y_hi.

    Do NOT just project the two endpoints: an endpoint can lie beyond the
    camera's horizon (homogeneous w flips sign) and corrupt the whole segment.
    Sample densely in pitch space, keep points in front of the camera and
    inside the frame, then dash UNIFORMLY along the pixel polyline (dashing in
    pitch space bunches up near the horizon). Restricting y to the players'
    zone keeps the line out of badly-extrapolated regions at the pitch edges.
    """
    import math

    import cv2
    import numpy as np

    h_img, w_img = img.shape[:2]
    pts = []
    n = 120
    for k in range(n + 1):
        y = y_lo + (y_hi - y_lo) * k / n
        v = Hinv @ np.array([line_x, y, 1.0])
        if v[2] <= 1e-9:
            continue
        px, py = v[0] / v[2], v[1] / v[2]
        if -50 <= px <= w_img + 50 and -50 <= py <= h_img + 50:
            pts.append((float(px), float(py)))
    if len(pts) < 2:
        return

    dash, gap = 16.0, 10.0
    pen_on, remaining = True, dash
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        seg = math.hypot(x1 - x0, y1 - y0)
        t = 0.0
        while t < seg:
            step = min(remaining, seg - t)
            if pen_on:
                a = (int(x0 + (x1 - x0) * t / seg), int(y0 + (y1 - y0) * t / seg))
                b = (int(x0 + (x1 - x0) * (t + step) / seg),
                     int(y0 + (y1 - y0) * (t + step) / seg))
                cv2.line(img, a, b, (0, 255, 255), 3)
            t += step
            remaining -= step
            if remaining <= 0:
                pen_on = not pen_on
                remaining = dash if pen_on else gap


MEDIA_DIR = tempfile.mkdtemp(prefix="athena_media_")


def render_annotated_video(video_path: str, frames: list, homography,
                           primary_frame_idx=None, line_x=None,
                           receiver_pid=None, offside=None) -> str | None:
    """Render the analysed clip: per-frame detection boxes and ball marker from
    the pipeline's own output, plus the offside line + flagged receiver during
    a ±1 s window around the decision moment. Returns the mp4 path, or None.

    Uses the boxes the analysis actually used (no re-detection), and encodes
    H.264 via the bundled imageio-ffmpeg so browsers can play it.
    """
    import cv2
    import imageio_ffmpeg
    import numpy as np

    by_idx = {f.frame_idx: f for f in frames}
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return None
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    Hinv = np.linalg.inv(np.array(homography, dtype=float)) if homography is not None else None
    window = int(fps)   # ±1 s around the decision moment

    out_path = os.path.join(MEDIA_DIR, f"{uuid.uuid4().hex}.mp4")
    writer = imageio_ffmpeg.write_frames(
        out_path, size=(w, h), fps=fps, pix_fmt_in="bgr24",
        output_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"])
    writer.send(None)

    idx = 0
    try:
        while True:
            ok, img = cap.read()
            if not ok or idx >= len(frames):
                break
            fs = by_idx.get(idx)
            in_window = (primary_frame_idx is not None
                         and abs(idx - primary_frame_idx) <= window)
            if in_window and Hinv is not None and line_x is not None:
                _draw_offside_line(img, Hinv, line_x)
            if fs is not None:
                for p in fs.players:
                    if p.box is None:
                        continue
                    x1, y1, x2, y2 = p.box
                    if in_window and receiver_pid is not None and p.pid == receiver_pid:
                        cv2.rectangle(img, (x1, y1), (x2, y2), (60, 60, 230), 3)
                        tag = "OFFSIDE" if offside else "ONSIDE"
                        (tw, th), _ = cv2.getTextSize(tag, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
                        lx = max(0, min(x1, w - tw - 10))
                        cv2.rectangle(img, (lx, y2 + 4), (lx + tw + 8, y2 + th + 12),
                                      (60, 60, 230), -1)
                        cv2.putText(img, tag, (lx + 4, y2 + th + 6),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)
                    else:
                        cv2.rectangle(img, (x1, y1), (x2, y2), (80, 200, 255), 2)
                if fs.ball.box is not None:
                    bx1, by1, bx2, by2 = fs.ball.box
                    bx, by = (bx1 + bx2) // 2, (by1 + by2) // 2
                    cv2.circle(img, (bx, by), max((bx2 - bx1) // 2 + 6, 10),
                               (0, 255, 255), 2)
            cv2.putText(img, "ATHENA ANALYSED CLIP", (w // 2 - 110, 24),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 255, 255), 1)
            writer.send(np.ascontiguousarray(img))
            idx += 1
    finally:
        cap.release()
        writer.close()
    return out_path


def _annotate_key_frame(video_path: str, frame_idx: int, homography,
                        line_x=None, flags=None, line_y_range=None,
                        model_name: str | None = None, conf: float = 0.18,
                        ball_conf: float = 0.10, imgsz: int = 1280):
    # Annotation is ONE frame, so it can afford a stronger detector and a
    # bigger inference size than the per-frame pipeline (nano): the displayed
    # frame should box every visible player even if the tracking pass missed
    # a few.
    """Render the analysis frame: player boxes (deduplicated), the ball if seen,
    the offside line when one applies, and labelled highlights.

    flags: list of ((pitch_x, pitch_y), label) -- each label is attached to the
    detection whose foot point projects nearest that pitch position (e.g. the
    offside receiver, or both players of a duel).

    Returns (data_url_jpeg, players_detected) or (None, 0) on failure. Heavy
    imports are local so the module stays importable without the CV stack.
    """
    import base64
    import cv2
    import numpy as np
    from ultralytics import YOLO

    cap = cv2.VideoCapture(video_path)
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
    ok, img = cap.read()
    cap.release()
    if not ok:
        return None, 0

    res = YOLO(model_name or ANNOTATE_MODEL).predict(img, classes=[0, 32],
                                   conf=min(conf, ball_conf), imgsz=imgsz,
                                   verbose=False)[0]
    boxes, ball_box, best_ball = [], None, 0.0
    for b in res.boxes:
        cls, bconf = int(b.cls[0]), float(b.conf[0])
        xyxy = tuple(map(int, b.xyxy[0].tolist()))
        if cls == 0 and bconf >= conf:
            boxes.append(xyxy)
        elif cls == 32 and bconf >= max(ball_conf, best_ball):
            ball_box, best_ball = xyxy, bconf

    # Drop duplicate boxes on the same person. Duplicates OVERLAP heavily;
    # two real players standing close do not -- so suppress by IoU, never by
    # mere proximity (a proximity rule was found to erase real players).
    def iou(a, b):
        ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
        iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
        inter = ix * iy
        union = ((a[2]-a[0]) * (a[3]-a[1]) + (b[2]-b[0]) * (b[3]-b[1]) - inter)
        return inter / union if union else 0.0

    deduped = []
    for b in sorted(boxes, key=lambda b: (b[2]-b[0]) * (b[3]-b[1]), reverse=True):
        if all(iou(b, k) < 0.45 for k in deduped):
            deduped.append(b)
    boxes = deduped

    H = np.array(homography, dtype=float) if homography is not None else None
    Hinv = np.linalg.inv(H) if H is not None else None

    def foot_pitch(b):
        x1, y1, x2, y2 = b
        v = H @ np.array([(x1 + x2) / 2.0, y2, 1.0])
        return np.array([v[0] / v[2], v[1] / v[2]])

    # Hide detections that project off the pitch (crowd, benches): bounds check
    # plus a box-height sanity gate. A fitted homography is not a physically
    # consistent camera, so a crowd pixel can WRAP to bogus on-pitch
    # coordinates -- but such a box betrays itself by its size relative to the
    # real players' boxes. Same logic and slacks as the perception filter.
    if H is not None and boxes:
        from athena.perception import YoloPerception
        grass = YoloPerception._on_grass
        boxes = [b for b in boxes
                 if abs(foot_pitch(b)[0]) <= 54.5 and abs(foot_pitch(b)[1]) <= 36.0
                 and grass(img, (b[0]+b[2]) / 2.0, b[3])]
        if boxes:
            hs = sorted(b[3] - b[1] for b in boxes)
            med_h = hs[len(hs) // 2]
            boxes = [b for b in boxes
                     if 0.45 * med_h <= (b[3] - b[1]) <= 2.2 * med_h]
        if ball_box is not None:
            bpx, bpy = (ball_box[0]+ball_box[2]) / 2.0, (ball_box[1]+ball_box[3]) / 2.0
            bc = H @ np.array([bpx, bpy, 1.0])
            bx, by = bc[0] / bc[2], bc[1] / bc[2]
            if abs(bx) > 57.5 or abs(by) > 39.0 or not grass(img, bpx, bpy):
                ball_box = None

    def pitch_to_px(x, y):
        v = Hinv @ np.array([x, y, 1.0])
        return int(v[0] / v[2]), int(v[1] / v[2])

    if Hinv is not None and line_x is not None:
        y_lo, y_hi = line_y_range if line_y_range else (-34.0, 34.0)
        _draw_offside_line(img, Hinv, line_x, y_lo, y_hi)

    # Attach each flag label to the nearest detection (in pitch metres) --
    # but only if it is genuinely the same player. Without the gate, a missed
    # detection made the label jump to whoever happened to be nearest, tens of
    # metres away.
    flag_by_box = {}
    if H is not None and boxes:
        for target_xy, label in (flags or []):
            target = np.array(target_xy)
            i = min(range(len(boxes)),
                    key=lambda i: np.linalg.norm(foot_pitch(boxes[i]) - target))
            if np.linalg.norm(foot_pitch(boxes[i]) - target) <= 3.0:
                flag_by_box.setdefault(i, label)

    for i, (x1, y1, x2, y2) in enumerate(boxes):
        tag = flag_by_box.get(i)
        if tag:
            cv2.rectangle(img, (x1, y1), (x2, y2), (60, 60, 230), 3)
            (tw, th), _ = cv2.getTextSize(tag, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
            lx = max(0, min(x1, img.shape[1] - tw - 10))   # keep label on screen
            cv2.rectangle(img, (lx, y2 + 4), (lx + tw + 8, y2 + th + 12), (60, 60, 230), -1)
            cv2.putText(img, tag, (lx + 4, y2 + th + 6),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)
        else:
            cv2.rectangle(img, (x1, y1), (x2, y2), (80, 200, 255), 2)

    if ball_box is not None:
        bx, by = (ball_box[0] + ball_box[2]) // 2, (ball_box[1] + ball_box[3]) // 2
        r = max((ball_box[2] - ball_box[0]) // 2 + 6, 10)
        cv2.circle(img, (bx, by), r, (0, 255, 255), 2)
        cv2.putText(img, "BALL", (bx - 18, by - r - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)

    cv2.putText(img, f"ATHENA - FRAME {frame_idx}",
                (img.shape[1] // 2 - 90, 24), cv2.FONT_HERSHEY_SIMPLEX,
                0.55, (200, 255, 255), 1)

    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        return None, len(boxes)
    return ("data:image/jpeg;base64," + base64.b64encode(buf).decode("ascii"),
            len(boxes))


def first_frame_jpeg(video_path: str):
    """First frame of a clip as (data_url, width, height) for the calibration
    click-screen. Raises ImportError if the CV stack is absent."""
    import base64
    import cv2

    cap = cv2.VideoCapture(video_path)
    ok, img = cap.read()
    cap.release()
    if not ok:
        return None, 0, 0
    h, w = img.shape[:2]
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        return None, 0, 0
    return ("data:image/jpeg;base64," + base64.b64encode(buf).decode("ascii"), w, h)


def solve_homography(pixel_pts: list, pitch_pts: list):
    """4+ clicked pixel<->pitch landmark pairs -> (3x3 matrix, RMS metres).

    With exactly 4 points this is an exact solve; with more, least squares.
    Raises ValueError on degenerate input (collinear points, <4 pairs).
    """
    import cv2
    import numpy as np

    if len(pixel_pts) < 4 or len(pixel_pts) != len(pitch_pts):
        raise ValueError("Need at least 4 pixel/pitch point pairs.")
    src = np.array(pixel_pts, dtype=np.float64)
    dst = np.array(pitch_pts, dtype=np.float64)
    H, _ = cv2.findHomography(src, dst, 0)
    if H is None or not np.all(np.isfinite(H)):
        raise ValueError("Could not solve a homography from these points "
                         "(are some of them on one straight line?).")
    proj = cv2.perspectiveTransform(src.reshape(-1, 1, 2), H).reshape(-1, 2)
    rms = float(np.sqrt(np.mean(np.sum((proj - dst) ** 2, axis=1))))
    return H.tolist(), rms


BUNDLED_HOMOGRAPHY = os.path.join(ROOT, "data", "clips", "alfheim_cam0_homography.json")
# Both clips come from the SAME fixed camera (Alfheim camera 0), so one saved
# calibration covers them -- demonstrated by the second match analysing cleanly
# with the calibration fitted on the first.
BUNDLED_CLIPS = {
    "stromsgodset": {
        "path": os.path.join(ROOT, "data", "clips", "alfheim_cam0_30s.mp4"),
        "label": "Tromsø IL vs Strømsgodset (2013-11-03)",
    },
    "anji": {
        "path": os.path.join(ROOT, "data", "clips", "alfheim_anji_30s.mp4"),
        "label": "Tromsø IL vs Anji (2013-11-07)",
    },
}
BUNDLED_CLIP = BUNDLED_CLIPS["stromsgodset"]["path"]   # back-compat


def analyze_bundled_clip(bank: CaseBank | None = None,
                         max_frames: int = DEFAULT_MAX_FRAMES,
                         sample: str = "stromsgodset") -> dict:
    """Analyze a bundled Alfheim sample clip with the saved calibration.

    One-click path so the real-video demo works without pasting homography
    JSON. Raises KeyError for an unknown sample name and FileNotFoundError if
    the clip/calibration aren't present (they ship in data/clips/; see the
    README there to re-download).
    """
    import json as _json
    clip = BUNDLED_CLIPS[sample]
    with open(BUNDLED_HOMOGRAPHY) as f:
        H = _json.load(f)["homography"]
    result = analyze_clip(clip["path"], bank=bank, homography=H,
                          max_frames=max_frames)
    result["title"] = os.path.basename(clip["path"]) + " (bundled sample)"
    result["subtitle"] = (clip["label"] + " (Alfheim research dataset), "
                          "calibrated camera — " + result["subtitle"])
    return result


def analyze_clip(video_path: str, bank: CaseBank | None = None,
                 homography=None, max_frames: int = DEFAULT_MAX_FRAMES) -> dict:
    """Run an uploaded clip through the YOLO perception backend, then the pipeline.

    Returns the same shape as analyze_sample() plus the visual-verdict fields:
    verdict / confidence_pct / frame_image (annotated key frame) / snapshot.
    If the optional CV stack is not installed, returns an empty result with a
    `notice` telling the user how to enable it -- the UI degrades gracefully
    rather than 500-ing.
    """
    bank = bank or load_bank()
    ctx = MatchContext()
    notice = None

    try:
        from athena.perception import YoloPerception
        # Auto-stride: long clips are sampled (every 2nd-4th frame at 30 fps)
        # so a 30-50 s upload analyses in ~1.5-2 min on CPU. Positions and
        # timing stay exact -- only the temporal sampling rate drops.
        import cv2
        cap = cv2.VideoCapture(video_path)
        src_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or max_frames
        cap.release()
        to_read = min(src_frames, max_frames)
        stride = max(1, round(to_read / TARGET_PROCESSED_FRAMES))
        frames = YoloPerception(video_path, homography=homography,
                                model_name=PIPELINE_MODEL,
                                max_frames=max_frames, stride=stride).frames()
    except ImportError:
        return {
            "title": os.path.basename(video_path),
            "subtitle": "Real-video analysis",
            "expect": None,
            "source": "uploaded clip",
            "reports": [],
            "verdict": None, "confidence_pct": None, "confidence_label": None,
            "n_similar": 0, "explanation": None,
            "frame_image": None, "snapshot": None, "video_file": None,
            "players_detected": 0, "frame_idx": None, "total_frames": 0,
            "notice": ("The video backend needs the optional CV stack. Install it "
                       "with:  pip install -r requirements.txt  (ultralytics, "
                       "opencv-python, numpy), then re-upload."),
        }

    if homography is None:
        # Without calibration, positions are raw pixels. Interpreting pixels as
        # metres produces confidently-wrong calls (a pixel y of 480 reads as
        # "ball over the touchline" -> spurious throw-in), so geometric analysis
        # is skipped entirely: detection boxes only, plus this notice.
        notice = ("No camera calibration supplied, so detections are in pixel "
                  "space and Laws-of-the-Game geometry (offside line, ball out "
                  "of play) cannot be evaluated. Calibrate by clicking 4+ pitch "
                  "landmarks after upload — or use the one-click bundled sample.")
        reports = []
    else:
        # Detected situations only -- kicks become offside checks (auto_offside),
        # duels become foul-probability reports, out-of-play becomes restarts.
        # If the clip contains none of those, ATHENA says so instead of
        # inventing a verdict.
        reports = analyze(frames, ctx, bank, auto_offside=True)

    primary = _primary_report(reports, frames)
    if primary is not None and primary.frame_idx is not None:
        key = next((f for f in frames if f.frame_idx == primary.frame_idx), frames[0])
    else:
        key = max(frames, key=lambda f: len([p for p in f.players if _on_pitch(p)])) \
            if frames else None

    # Annotation inputs derived from the primary situation.
    line_x, flags = None, []
    offside_flag = None
    receiver_pid = None
    if primary is not None and key is not None:
        ev = primary.evidence
        if primary.situation == "offside":
            receiver_pid = ev.get("receiver_pid")
            offside_flag = primary.probabilities.get("offside", 0) >= 50
            defender = key.player(ev.get("second_last_defender_pid"))
            line_x = defender.pos.x if defender is not None else None
            rec = key.player(receiver_pid)
            if rec is not None:
                flags.append(((rec.pos.x, rec.pos.y),
                              "OFFSIDE" if offside_flag else "ONSIDE"))
        elif primary.situation == "foul":
            for pid_key, tag in (("aggressor_pid", "CHALLENGE"), ("victim_pid", "DUEL")):
                p = key.player(ev.get(pid_key))
                if p is not None:
                    flags.append(((p.pos.x, p.pos.y), tag))

    snapshot, frame_image, players_detected = None, None, 0
    if key is not None:
        snapshot = _frame_snapshot(key, line_x, receiver_pid, offside_flag)
        # Broadcast-style: draw the line only across the zone where the players
        # are (plus margin) -- full touchline-to-touchline extends into regions
        # where the calibration extrapolates poorly (e.g. past the far line).
        ys = [p.pos.y for p in key.players if _on_pitch(p)]
        line_y_range = (max(-34.0, min(ys) - 4.0), min(34.0, max(ys) + 4.0)) \
            if ys else None
        try:
            frame_image, players_detected = _annotate_key_frame(
                video_path, key.frame_idx, homography,
                line_x=line_x, flags=flags, line_y_range=line_y_range)
        except Exception:
            frame_image, players_detected = None, len(key.players)
        players_detected = players_detected or len(key.players)

    # NOTE: render_annotated_video() can produce the full annotated clip, but
    # the product decision (user feedback) is freeze-frame results only -- the
    # decision still IS the deliverable, and skipping the render keeps the
    # analysis fast.

    subtitle = f"Real-video analysis ({len(frames)} frames)"
    if homography is not None and primary is None:
        subtitle += " — no decision-worthy situation recognised in this clip"

    result = {
        "title": os.path.basename(video_path),
        "subtitle": subtitle,
        "expect": None,
        "source": "uploaded clip",
        "reports": [report_to_dict(r) for r in reports],
        "frame_image": frame_image,
        "snapshot": snapshot,
        "players_detected": players_detected,
        "frame_idx": key.frame_idx if key is not None else None,
        # Source-frame count, so "Frame 231 of 900" reads in clip time even
        # when only every Nth frame was processed.
        "total_frames": (frames[-1].frame_idx + 1) if frames else 0,
        "notice": notice,
    }
    _verdict_summary(result, headline=report_to_dict(primary) if primary else None)
    return result
