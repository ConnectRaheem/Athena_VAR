import React, { useRef, useState } from "react";
import Calibrate from "./Calibrate.jsx";
import { uploadClip } from "../api.js";

export default function ClipUpload({ onAnalyzeUploaded, onAnalyzeBundled, busy }) {
  const [maxFrames, setMaxFrames] = useState(1500);
  const [upload, setUpload] = useState(null);   // {token, frame, width, height, filename}
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);
  const inputRef = useRef(null);

  async function handleFile(file) {
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      const up = await uploadClip(file);
      if (up.notice) setError(up.notice);
      setUpload(up.frame ? up : null);
    } catch (e) {
      setError(e.message);
    } finally {
      setUploading(false);
    }
  }

  // Step 2: clip uploaded -> calibration screen.
  if (upload) {
    return (
      <div className="upload">
        <div className="upload__row upload__row--head">
          <strong>{upload.filename}</strong>
          <label>
            Max frames
            <input type="number" min="10" max="2000" value={maxFrames}
                   onChange={(e) => setMaxFrames(Number(e.target.value))} />
          </label>
          <button className="link" disabled={busy} onClick={() => setUpload(null)}>
            ← different clip
          </button>
        </div>
        <Calibrate
          upload={upload}
          busy={busy}
          onCalibrated={(H) => onAnalyzeUploaded(upload.token, maxFrames, H)}
          onSkip={() => onAnalyzeUploaded(upload.token, maxFrames, null)}
        />
      </div>
    );
  }

  // Step 1: pick a clip (or run the bundled sample).
  return (
    <div className="upload">
      <div className="bundled">
        <div>
          <strong>Try a bundled sample</strong>
          <p className="hint">
            30 s clips from the Alfheim research dataset, camera already
            calibrated — annotated video, offside line and verdict in one
            click. Two different matches from the same camera.
          </p>
        </div>
        <div className="bundled__buttons">
          <button className="primary" disabled={busy || uploading}
                  onClick={() => onAnalyzeBundled(maxFrames, "stromsgodset")}>
            {busy ? "Analysing…" : "Sample 1 · vs Strømsgodset"}
          </button>
          <button className="primary" disabled={busy || uploading}
                  onClick={() => onAnalyzeBundled(maxFrames, "anji")}>
            {busy ? "Analysing…" : "Sample 2 · vs Anji"}
          </button>
        </div>
      </div>

      <div className="upload__divider">or upload your own</div>

      <div
        className="dropzone"
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          handleFile(e.dataTransfer.files[0]);
        }}
      >
        <input ref={inputRef} type="file" accept="video/*" hidden
               onChange={(e) => handleFile(e.target.files[0])} />
        <span>{uploading ? "Uploading…" : "Drag a clip here, or click to choose"}</span>
      </div>
      <p className="hint">
        Upload a 30–50 second clip. After upload you’ll calibrate the camera by
        clicking 4+ pitch landmarks on the first frame — that’s what enables the
        offside line and out-of-play geometry. You’ll get the verdict and the
        frozen decision frame in about 1.5–2 minutes.
      </p>
      {error && <p className="error">⚠ {error}</p>}
    </div>
  );
}
