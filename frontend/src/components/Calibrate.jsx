import React, { useRef, useState } from "react";
import { LANDMARK_GROUPS, landmarkById } from "../pitchLandmarks.js";
import { solveCalibration } from "../api.js";

// Click-to-calibrate: click 4+ pitch landmarks on the first frame, name each
// one, and solve the pixel->pitch homography.
export default function Calibrate({ upload, onCalibrated, onSkip, busy }) {
  const [points, setPoints] = useState([]);   // {px, py, landmark}
  const [solving, setSolving] = useState(false);
  const [solved, setSolved] = useState(null); // {homography, rms_m}
  const [error, setError] = useState(null);
  const imgRef = useRef(null);

  const assigned = points.filter((p) => p.landmark);
  const usedIds = new Set(assigned.map((p) => p.landmark));
  const ready = assigned.length >= 4 && usedIds.size === assigned.length;

  function addPoint(e) {
    const img = imgRef.current;
    const rect = img.getBoundingClientRect();
    const px = (e.clientX - rect.left) * (upload.width / rect.width);
    const py = (e.clientY - rect.top) * (upload.height / rect.height);
    setPoints((ps) => [...ps, { px: Math.round(px), py: Math.round(py), landmark: "" }]);
    setSolved(null);
  }

  function setLandmark(i, id) {
    setPoints((ps) => ps.map((p, j) => (j === i ? { ...p, landmark: id } : p)));
    setSolved(null);
  }

  function removePoint(i) {
    setPoints((ps) => ps.filter((_, j) => j !== i));
    setSolved(null);
  }

  async function solve() {
    setSolving(true);
    setError(null);
    try {
      const pix = assigned.map((p) => [p.px, p.py]);
      const pit = assigned.map((p) => {
        const l = landmarkById(p.landmark);
        return [l.x, l.y];
      });
      setSolved(await solveCalibration(pix, pit));
    } catch (e) {
      setError(e.message);
    } finally {
      setSolving(false);
    }
  }

  return (
    <div className="calibrate">
      <p className="hint">
        Click <strong>4 or more</strong> pitch landmarks you can identify in the
        frame (corner flags, penalty-box corners, the centre spot…), then tell
        ATHENA which is which. Spread them out — don’t pick points on one line.
        “Near” = the touchline at the bottom of your image.
      </p>

      <div className="calibrate__stage">
        <img
          ref={imgRef}
          src={upload.frame}
          alt="First frame — click pitch landmarks"
          onClick={addPoint}
          draggable={false}
        />
        {points.map((p, i) => (
          <span
            key={i}
            className={`calib-marker ${p.landmark ? "calib-marker--ok" : ""}`}
            style={{
              left: `${(p.px / upload.width) * 100}%`,
              top: `${(p.py / upload.height) * 100}%`,
            }}
          >
            {i + 1}
          </span>
        ))}
      </div>

      {points.length === 0 && (
        <p className="empty">No points yet — click on the frame above.</p>
      )}

      <ul className="calib-points">
        {points.map((p, i) => (
          <li key={i}>
            <span className="calib-points__idx">{i + 1}</span>
            <span className="calib-points__px">({p.px}, {p.py}) px</span>
            <select value={p.landmark} onChange={(e) => setLandmark(i, e.target.value)}>
              <option value="">— which landmark is this? —</option>
              {LANDMARK_GROUPS.map((g) => (
                <optgroup key={g.group} label={g.group}>
                  {g.items.map((l) => (
                    <option key={l.id} value={l.id}
                            disabled={usedIds.has(l.id) && p.landmark !== l.id}>
                      {l.label}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
            <button className="link" onClick={() => removePoint(i)}>remove</button>
          </li>
        ))}
      </ul>

      {error && <p className="error">⚠ {error}</p>}
      {solved && (
        <p className="calib-ok">
          ✓ Calibration solved — reprojection error {solved.rms_m} m
          {solved.rms_m > 2 && " (high: re-check the clicked points)"}
        </p>
      )}

      <div className="calibrate__actions">
        <button className="primary" disabled={!ready || solving || busy} onClick={solve}>
          {solving ? "Solving…" : `Compute calibration (${assigned.length}/4+)`}
        </button>
        <button className="primary" disabled={!solved || busy}
                onClick={() => onCalibrated(solved.homography)}>
          {busy ? "Analysing…" : "Analyze with calibration →"}
        </button>
        <button className="link" disabled={busy} onClick={onSkip}>
          Skip — detection only (no offside line)
        </button>
      </div>
    </div>
  );
}
