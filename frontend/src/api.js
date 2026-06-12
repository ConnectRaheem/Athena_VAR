// Thin API client. In dev, Vite proxies /api -> FastAPI (see vite.config.js); in
// production the API is same-origin. Override with VITE_API_BASE if needed.
const BASE = import.meta.env.VITE_API_BASE || "";

async function asJson(res) {
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail || detail;
    } catch (_) {
      /* non-JSON error body */
    }
    throw new Error(detail);
  }
  return res.json();
}

export async function getSamples() {
  const data = await asJson(await fetch(`${BASE}/api/samples`));
  return data.samples;
}

export async function analyzeSample(name) {
  const body = new FormData();
  body.append("name", name);
  return asJson(await fetch(`${BASE}/api/analyze/sample`, { method: "POST", body }));
}

export async function analyzeClip(file, maxFrames = 300, homography = "") {
  const body = new FormData();
  body.append("clip", file);
  body.append("max_frames", String(maxFrames));
  if (homography.trim()) body.append("homography", homography.trim());
  return asJson(await fetch(`${BASE}/api/analyze/clip`, { method: "POST", body }));
}

export async function analyzeBundledClip(maxFrames = 300, sample = "stromsgodset") {
  const body = new FormData();
  body.append("max_frames", String(maxFrames));
  body.append("sample", sample);
  return asJson(await fetch(`${BASE}/api/analyze/bundled-clip`, { method: "POST", body }));
}

export async function uploadClip(file) {
  const body = new FormData();
  body.append("clip", file);
  return asJson(await fetch(`${BASE}/api/clip/upload`, { method: "POST", body }));
}

export async function solveCalibration(pixelPts, pitchPts) {
  return asJson(await fetch(`${BASE}/api/calibration/solve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pixel_pts: pixelPts, pitch_pts: pitchPts }),
  }));
}

export async function analyzeUploaded(token, maxFrames = 300, homography = null) {
  const body = new FormData();
  body.append("token", token);
  body.append("max_frames", String(maxFrames));
  if (homography) body.append("homography", JSON.stringify(homography));
  return asJson(await fetch(`${BASE}/api/analyze/uploaded`, { method: "POST", body }));
}
