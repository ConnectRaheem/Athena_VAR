# Sample clips

Files:

- `alfheim_cam0_30s.mp4` — **use this one** (the raw `.h264` remuxed into MP4 so
  OpenCV can decode it; same bits, no re-encode).
- `alfheim_cam0_30s.h264` — the original concatenated raw segments.
- `alfheim_cam0_homography.json` — pixel→pitch homography for this camera,
  auto-fitted against the dataset's ZXY sensor ground truth (inlier RMS 0.42 m).
  Pass it to `service.analyze_clip(...)` or the `/api/analyze/clip` `homography`
  field. Validation results: `docs/VALIDATION.md`.
- `yolov8n.pt` — pretrained YOLOv8-nano weights (auto-downloaded by ultralytics).

## alfheim_cam0_30s (source)

~30 seconds (10 × 3 s raw H.264 segments, concatenated) from **camera 0** of the
Alfheim Stadium dataset: Tromsø IL vs Strømsgodset, 2013-11-03, first half
(~18:01 local). Wide static view from an elevated position — suitable for
player/ball detection tests and offside experiments.

- **Source:** Simula Research Laboratory, https://datasets.simula.no/alfheim/
- **License/terms:** published for research and education. If results using this
  data are published, cite:

  > S. A. Pettersen et al., "Soccer Video and Player Position Dataset",
  > *Proceedings of ACM MMSys 2014*. DOI: 10.1145/2557642.2563677

- The same dataset also provides **ZXY sensor-based player positions (CSV)** for
  these matches — useful later as ground truth for validating ATHENA's
  perception layer (see `docs/POC_PLAN.md`).

Notes for this repo:

- The file is a raw H.264 elementary stream (no container). OpenCV decodes it
  directly; FPS metadata may be absent, in which case the perception layer
  falls back to 25 fps.
- Re-download / extend: the segments are listed under
  `https://datasets.simula.no/downloads/alfheim/2013-11-03/First%20Half/0/`
  and raw H.264 Annex-B segments can be concatenated with plain `cat`.
- Do **not** add broadcast/pirated footage here. Licensed or research-published
  sources only — see docs/POC_PLAN.md for the approved list.
