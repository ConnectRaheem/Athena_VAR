import React from "react";

const VERDICT_CLASS = {
  offside: "flag", foul: "flag", handball: "flag",
  onside: "clear", no_foul: "clear", no_handball: "clear",
  inconclusive: "neutral",
};

export default function VerdictBanner({ result }) {
  if (!result.verdict) return null;
  const cls = VERDICT_CLASS[result.verdict] || "neutral";
  const sub = [];
  if (result.frame_idx != null && result.total_frames)
    sub.push(`Frame ${result.frame_idx} of ${result.total_frames} analysed`);
  if (result.players_detected)
    sub.push(`${result.players_detected} players detected`);

  return (
    <div className={`verdict verdict--${cls}`}>
      <div className="verdict__word">{result.verdict.replace(/_/g, " ")}</div>
      {sub.length > 0 && <div className="verdict__sub">{sub.join(" · ")}</div>}
    </div>
  );
}
