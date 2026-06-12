"""End-to-end analysis: perception -> events -> decision reports.

This is the orchestration objective (#6): hand it a stream of frames and it
returns ATHENA decision-support reports for every situation it recognises.
"""

from __future__ import annotations

from .casebank import CaseBank
from .core import MatchContext
from .events import detect_events
from .offside import evaluate_offside
from .decision import (
    DecisionReport, report_for_offside, report_for_restart, report_for_challenge,
)


def analyze(frames: list, ctx: MatchContext, bank: CaseBank,
            queries: list | None = None, auto_offside: bool = False,
            offside_debounce_s: float = 2.0) -> list:
    """Return a list of DecisionReport for one clip.

    queries: optional explicit situations to evaluate that aren't pure
    out-of-play geometry, e.g. an offside check at the moment a pass is made:
        {"type": "offside", "frame_idx": 12,
         "attacking_team": "A", "receiver_pid": 7}

    auto_offside: evaluate offside at every detected kick (Law 11's "moment a
    team-mate plays the ball"), judging the kicking team's most-forward
    attacker. This is how the real-video path gets offside checks without an
    operator naming the pass moment. Kicks by the same team within
    offside_debounce_s of the previous check are skipped (a dribble is many
    small "kicks", one passage of play needs one check).
    """
    reports: list = []
    frame_by_idx = {f.frame_idx: f for f in frames}

    def _add(report: DecisionReport, frame_idx: int) -> None:
        report.frame_idx = frame_idx     # so consumers can show the moment
        reports.append(report)

    # 1. Deterministic + subjective events found from the frame stream.
    last_auto = {}                      # team -> t of last auto offside check
    for ev in detect_events(frames, ctx):
        if ev.kind == "ball_out" and ev.subtype in ("throw_in", "corner", "goal_kick"):
            _add(report_for_restart(ev), ev.frame_idx)
        elif ev.kind == "challenge":
            _add(report_for_challenge(ev, bank), ev.frame_idx)
        elif ev.kind == "kick" and auto_offside and ev.team_in_possession:
            team = ev.team_in_possession
            if ev.t - last_auto.get(team, -1e9) < offside_debounce_s:
                continue
            fr = frame_by_idx.get(ev.frame_idx)
            if fr is None:
                continue
            # Law 11 needs the second-last defender: with fewer than 4 visible
            # defenders the real defensive line may be out of frame, and the
            # "line" computed from a partial view would be confidently wrong.
            if sum(1 for p in fr.players if p.team != team) < 4:
                continue
            last_auto[team] = ev.t
            off = evaluate_offside(fr, ctx, team)   # most-forward attacker
            _add(report_for_offside(off), ev.frame_idx)

    # 2. Explicit queries (offside needs the "ball played" moment + receiver).
    for q in (queries or []):
        if q.get("type") == "offside":
            fr = frame_by_idx.get(q["frame_idx"])
            if fr is None:
                continue
            off = evaluate_offside(fr, ctx, q["attacking_team"], q.get("receiver_pid"))
            _add(report_for_offside(off), q["frame_idx"])

    return reports
