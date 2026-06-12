import React from "react";
import PitchView from "./PitchView.jsx";
import ReportCard from "./ReportCard.jsx";
import VerdictBanner from "./VerdictBanner.jsx";

function StatPanel({ label, children }) {
  return (
    <aside className="stat">
      <div className="stat__label">{label}</div>
      {children}
    </aside>
  );
}

export default function AnalysisView({ result, onReset }) {
  const confClass = { high: "high", medium: "med", low: "low" }[result.confidence_label] || "med";

  return (
    <section className="analysis">
      <VerdictBanner result={result} />

      {result.notice && <p className="notice">{result.notice}</p>}

      <div className="analysis__grid">
        <div className="frame-card">
          <div className="frame-card__head">DECISION FRAME</div>
          {result.frame_image ? (
            <img className="frame-card__img" src={result.frame_image}
                 alt={`Frozen decision frame ${result.frame_idx ?? ""}`} />
          ) : result.snapshot ? (
            <PitchView snapshot={result.snapshot} />
          ) : (
            <p className="empty">No frame available.</p>
          )}
          {["offside", "onside"].includes(result.verdict) && (
            <p className="frame-card__note">
              The dashed line is the offside line: drawn through the
              second-last defender, parallel to the goal line. Its angle on
              screen follows the camera’s perspective — with a side-on TV
              camera it looks “straight”, with an end-of-pitch camera like
              this one it runs diagonally, exactly like the painted pitch
              lines do.
            </p>
          )}
          <div className="frame-card__caption">
            {result.title.replace(/_/g, " ")} — {result.subtitle}
            {result.expect && <em>  Expected: {result.expect}</em>}
          </div>
        </div>

        <div className="analysis__side">
          {result.confidence_pct != null && (
            <StatPanel label="CONFIDENCE SCORE">
              <div className={`stat__big stat__big--${confClass}`}>{result.confidence_pct}%</div>
              <div className={`stat__tag stat__tag--${confClass}`}>
                {result.confidence_label} confidence
              </div>
              <div className="stat__bar">
                <span style={{ width: `${result.confidence_pct}%` }} />
              </div>
            </StatPanel>
          )}

          <StatPanel label="HISTORICAL CASES">
            <div className="stat__big">{result.n_similar ?? 0}</div>
            <div className="stat__hint">similar decisions found in the case bank</div>
          </StatPanel>

          {result.explanation && (
            <StatPanel label="AI EXPLANATION">
              <p className="stat__text">{result.explanation}</p>
            </StatPanel>
          )}
        </div>
      </div>

      {result.reports.length > 1 && (
        <details className="all-reports">
          <summary>All {result.reports.length} decision reports</summary>
          <div className="report-grid">
            {result.reports.map((r, i) => <ReportCard key={i} report={r} />)}
          </div>
        </details>
      )}
      {result.reports.length === 0 && (
        <p className="empty">No situation recognised in this input.</p>
      )}

      <button className="again" onClick={onReset}>← Analyse another clip</button>
    </section>
  );
}
