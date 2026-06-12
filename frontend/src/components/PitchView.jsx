import React from "react";

// 2-D pitch rendering of a frame snapshot (used when there is no video frame,
// i.e. the synthetic sample scenarios). Pitch coords: x in [-52.5, 52.5],
// y in [-34, 34], origin at the centre spot.
const W = 105, H = 68, PAD = 4;

function sx(x) { return x + W / 2 + PAD; }
function sy(y) { return -y + H / 2 + PAD; }   // image y grows downward

const TEAM_FILL = { A: "#f0f0f0", B: "#e3554f" };

export default function PitchView({ snapshot }) {
  if (!snapshot) return null;
  const { players, ball, line_x, receiver_pid, offside } = snapshot;

  return (
    <svg
      className="pitch"
      viewBox={`0 0 ${W + 2 * PAD} ${H + 2 * PAD}`}
      role="img"
      aria-label="Pitch view of the analysed frame"
    >
      <rect x={PAD} y={PAD} width={W} height={H} className="pitch__grass" />
      {/* halfway line, centre circle, boxes */}
      <line x1={sx(0)} y1={sy(34)} x2={sx(0)} y2={sy(-34)} className="pitch__line" />
      <circle cx={sx(0)} cy={sy(0)} r={9.15} className="pitch__line pitch__line--fill-none" />
      {[-1, 1].map((s) => (
        <g key={s}>
          <rect x={s < 0 ? sx(-52.5) : sx(52.5 - 16.5)} y={sy(20.16)}
                width={16.5} height={40.32} className="pitch__line pitch__line--fill-none" />
          <rect x={s < 0 ? sx(-52.5) : sx(52.5 - 5.5)} y={sy(9.16)}
                width={5.5} height={18.32} className="pitch__line pitch__line--fill-none" />
          <rect x={s < 0 ? sx(-52.5) - 1.2 : sx(52.5)} y={sy(3.66)}
                width={1.2} height={7.32} className="pitch__goal" />
        </g>
      ))}

      {/* offside line */}
      {line_x != null && (
        <line x1={sx(line_x)} y1={sy(34)} x2={sx(line_x)} y2={sy(-34)}
              className="pitch__offside-line" />
      )}

      {/* ball */}
      <circle cx={sx(ball.x)} cy={sy(ball.y)} r={0.9} className="pitch__ball" />

      {/* players */}
      {players.map((p) => {
        const flagged = receiver_pid != null && p.pid === receiver_pid;
        return (
          <g key={`${p.team}-${p.pid}`}>
            <circle cx={sx(p.x)} cy={sy(p.y)} r={1.6}
                    fill={TEAM_FILL[p.team] || "#999"}
                    className={flagged ? "pitch__player pitch__player--flag" : "pitch__player"} />
            <text x={sx(p.x)} y={sy(p.y) - 2.4} className="pitch__pid">{p.pid}</text>
            {flagged && (
              <text x={sx(p.x)} y={sy(p.y) + 5.2} className="pitch__flag-label">
                {offside ? "OFFSIDE" : "JUDGED"}
              </text>
            )}
          </g>
        );
      })}
    </svg>
  );
}
