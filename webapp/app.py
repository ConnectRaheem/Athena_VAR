"""ATHENA decision-support API (FastAPI).

JSON endpoints consumed by the React frontend:

    GET  /api/health
    GET  /api/samples                 -> the built-in synthetic situations
    POST /api/analyze/sample          -> run one named synthetic scenario
    POST /api/analyze/clip            -> upload a clip, run YOLO perception + pipeline

Run (dev):
    pip install -r requirements.txt          # at minimum: fastapi uvicorn python-multipart
    uvicorn webapp.app:app --reload --port 8000

The decision logic lives in webapp/service.py (framework-independent); this module
is only HTTP plumbing. If the optional CV stack isn't installed, /api/analyze/clip
returns a friendly notice instead of erroring.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import time
import uuid
from typing import Optional

from fastapi import Body, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from webapp import service

app = FastAPI(title="ATHENA Decision Support", version="0.1.0")

# The React dev server (Vite, :5173) calls this API directly in development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Cache the case bank once at startup rather than reloading per request.
_BANK = service.load_bank()


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "version": app.version, "cases": len(_BANK.cases)}


@app.get("/api/samples")
def samples() -> dict:
    return {"samples": service.list_samples()}


@app.post("/api/analyze/sample")
def analyze_sample(name: str = Form(...)) -> dict:
    try:
        return service.analyze_sample(name, bank=_BANK)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown sample '{name}'.")


# --- click-to-calibrate flow -------------------------------------------------
# Clips are uploaded once, kept in a private temp dir under a token, then the
# UI shows the first frame for landmark clicking, solves the homography, and
# finally analyses by token (no second upload of a large file).
_UPLOAD_DIR = tempfile.mkdtemp(prefix="athena_clips_")
_UPLOADS: dict = {}                  # token -> (path, created_at)
_UPLOAD_TTL_S = 2 * 3600


def _prune_uploads() -> None:
    now = time.time()
    for token, (path, created) in list(_UPLOADS.items()):
        if now - created > _UPLOAD_TTL_S:
            _UPLOADS.pop(token, None)
            try:
                os.unlink(path)
            except OSError:
                pass


@app.post("/api/clip/upload")
async def upload_clip(clip: UploadFile = File(...)) -> dict:
    """Persist a clip and return a token + its first frame for calibration."""
    _prune_uploads()
    suffix = os.path.splitext(clip.filename or "")[1] or ".mp4"
    token = uuid.uuid4().hex
    path = os.path.join(_UPLOAD_DIR, token + suffix)
    with open(path, "wb") as f:
        shutil.copyfileobj(clip.file, f)
    _UPLOADS[token] = (path, time.time())

    frame, width, height = None, 0, 0
    notice = None
    try:
        frame, width, height = service.first_frame_jpeg(path)
        if frame is None:
            raise HTTPException(status_code=400,
                                detail="Could not decode the video. Is it a valid clip?")
    except ImportError:
        notice = ("The CV stack is not installed on the server, so the frame "
                  "preview and analysis are unavailable. "
                  "pip install -r requirements.txt")
    return {"token": token, "frame": frame, "width": width, "height": height,
            "filename": clip.filename, "notice": notice}


@app.post("/api/calibration/solve")
def calibration_solve(payload: dict = Body(...)) -> dict:
    """{pixel_pts: [[px,py],...], pitch_pts: [[x,y],...]} -> homography + RMS."""
    try:
        H, rms = service.solve_homography(payload.get("pixel_pts", []),
                                          payload.get("pitch_pts", []))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ImportError:
        raise HTTPException(status_code=503,
                            detail="CV stack not installed on the server.")
    return {"homography": H, "rms_m": round(rms, 3)}


@app.post("/api/analyze/uploaded")
def analyze_uploaded(
    token: str = Form(...),
    max_frames: int = Form(service.DEFAULT_MAX_FRAMES),
    homography: Optional[str] = Form(None),
) -> dict:
    """Analyze a previously uploaded clip by its token."""
    entry = _UPLOADS.get(token)
    if entry is None:
        raise HTTPException(status_code=404,
                            detail="Upload expired or unknown token; re-upload the clip.")
    H = None
    if homography:
        try:
            H = json.loads(homography)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="homography must be valid JSON.")
    return _publish_video(service.analyze_clip(entry[0], bank=_BANK, homography=H,
                                               max_frames=max_frames))


# Rendered annotated videos: service returns a local mp4 path; we expose it
# under a token URL so the React app can stream it with a <video> tag.
_VIDEOS: dict = {}


def _publish_video(result: dict) -> dict:
    path = result.pop("video_file", None)
    if path and os.path.isfile(path):
        token = uuid.uuid4().hex
        _VIDEOS[token] = path
        result["video_url"] = f"/api/media/{token}.mp4"
    else:
        result["video_url"] = None
    return result


@app.get("/api/media/{name}")
def media(name: str) -> FileResponse:
    token = os.path.splitext(name)[0]
    path = _VIDEOS.get(token)
    if path is None or not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Unknown or expired media token.")
    return FileResponse(path, media_type="video/mp4")


@app.post("/api/analyze/bundled-clip")
def analyze_bundled_clip(max_frames: int = Form(service.DEFAULT_MAX_FRAMES),
                         sample: str = Form("stromsgodset")) -> dict:
    """A shipped Alfheim sample clip + the saved camera calibration."""
    try:
        return _publish_video(
            service.analyze_bundled_clip(bank=_BANK, max_frames=max_frames,
                                         sample=sample))
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown sample '{sample}'.")
    except FileNotFoundError as e:
        raise HTTPException(status_code=404,
                            detail=f"Bundled sample clip not available: {e}")


@app.post("/api/analyze/clip")
async def analyze_clip(
    clip: UploadFile = File(...),
    max_frames: int = Form(service.DEFAULT_MAX_FRAMES),
    # typing.Optional, not `str | None`: FastAPI evaluates this annotation at
    # runtime and the `|` union syntax doesn't exist on Python 3.9.
    homography: Optional[str] = Form(None),
) -> dict:
    """Accept a recorded clip, persist it to a temp file, and analyse it.

    `homography` (optional) is a JSON 3x3 matrix [[..],[..],[..]] mapping pixel
    coordinates to pitch metres. Without it, pitch geometry is approximate.
    """
    H = None
    if homography:
        try:
            H = json.loads(homography)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="homography must be valid JSON.")

    suffix = os.path.splitext(clip.filename or "")[1] or ".mp4"
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        shutil.copyfileobj(clip.file, tmp)
        tmp.close()
        return _publish_video(service.analyze_clip(tmp.name, bank=_BANK,
                                                   homography=H, max_frames=max_frames))
    finally:
        os.unlink(tmp.name)


# Serve the built React app (frontend/dist) if it exists, so the whole thing can
# run as one process in a demo. In dev you use the Vite server instead.
_DIST = os.path.join(ROOT, "frontend", "dist")
if os.path.isdir(_DIST):
    app.mount("/", StaticFiles(directory=_DIST, html=True), name="frontend")
