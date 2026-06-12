import React, { useState } from "react";

const CONFIDENCE_CLASS = { high: "high", medium: "med", low: "low" };

// Colour the leading outcome per situation; everything else is neutral grey.
function barClass(label) {
  if (["foul", "offside", "handball"].includes(label)) return "bar-flag";
  if (["no_foul", "onside", "no_handball"].includes(label)) return "bar-clear";
  return "bar-neutral";
}

export default function ReportCard({ report }) {
  const [showEvidence, setShowEvidence] = useState(false);
  const conf = CONFIDENCE_CLASS[report.confidence] || "med";

  return (
    <article className="report">
      <header className="report__head">
        <div>
          <h3>{report.situation.replace(/_/g, " ")}</h3>
          <span className="report__law">{report.law}</span>
        </div>
        <span className={`badge badge--${conf}`}>{report.confidence} confidence</span>
      </header>

      <ul className="probs">
        {report.probabilities.map((p) => (
          <li key={p.label} className="prob">
            <span className="prob__label">{p.label.replace(/_/g, " ")}</span>
            <span className="prob__track">
              <span
                className={`prob__bar ${barClass(p.label)}`}
                style={{ width: `${Math.max(p.pct, 2)}%` }}
              />
            </span>
            <span className="prob__pct">{Math.round(p.pct)}%</span>
          </li>
        ))}
      </ul>

      <dl className="meta">
        {report.team_favored && (
          <div>
            <dt>Likely in favour of</dt>
            <dd>Team {report.team_favored}</dd>
          </div>
        )}
        <div>
          <dt>Similar historical situations</dt>
          <dd>{report.n_similar}</dd>
        </div>
      </dl>

      <p className="report__why">{report.explanation}</p>

      {report.evidence && Object.keys(report.evidence).length > 0 && (
        <div className="evidence">
          <button className="link" onClick={() => setShowEvidence((v) => !v)}>
            {showEvidence ? "Hide" : "Show"} evidence
          </button>
          {showEvidence && (
            <table>
              <tbody>
                {Object.entries(report.evidence).map(([k, v]) => (
                  <tr key={k}>
                    <td>{k}</td>
                    <td>{String(v)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </article>
  );
}
