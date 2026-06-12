"""Detect candidate match events from a synchronised frame stream.

These are the moments ATHENA should reason about:

  * ball_out  -> classified as throw_in / corner / goal_kick (deterministic geometry)
  * kick      -> a player plays the ball (sharp change in ball velocity)
  * challenge -> two opponents in close contact near the ball (foul candidate)

Out-of-play classification is fully determined by the Laws of the Game given
who last touched the ball; foul/handball candidates are only *flagged* here --
the subjective probability comes later from the historical case bank.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .core import (
    FrameState, MatchContext, Vec2, dist,
    crossed_touchline, crossed_goal_line, is_between_posts,
)


@dataclass
class Event:
    kind: str                       # "ball_out" | "kick" | "challenge"
    subtype: str | None             # e.g. "throw_in", "corner", "goal_kick"
    frame_idx: int
    t: float
    primary_pid: int | None = None  # main player involved
    secondary_pid: int | None = None
    team_in_possession: str | None = None
    awarded_to: str | None = None   # team the restart is awarded to
    aggressor_team: str | None = None   # challenge: faster player into the duel
    victim_team: str | None = None      # challenge: would get the free kick if foul
    features: dict = field(default_factory=dict)
    note: str = ""


# --- Ball out of play -------------------------------------------------------

def _classify_ball_out(frame: FrameState, ctx: MatchContext) -> Event | None:
    pos = frame.ball.pos
    last_team = frame.last_touch_team

    if crossed_touchline(pos):
        # Law 15: throw-in to the opponents of whoever last touched it.
        awarded = ctx.opponent(last_team) if last_team else None
        return Event("ball_out", "throw_in", frame.frame_idx, frame.t,
                     primary_pid=frame.last_touch_pid,
                     team_in_possession=last_team, awarded_to=awarded,
                     features={"y": pos.y, "x": pos.x},
                     note="Ball fully crossed the touchline.")

    if crossed_goal_line(pos):
        if is_between_posts(pos) and frame.ball.z < 2.44:
            # Within the goal frame -> goal (out of PoC scope, flagged only).
            return Event("ball_out", "goal", frame.frame_idx, frame.t,
                         team_in_possession=last_team,
                         features={"y": pos.y, "x": pos.x},
                         note="Ball crossed the goal line between the posts.")
        # Which goal line did it cross, and who defends it?
        crossed_x_sign = 1 if pos.x > 0 else -1
        defending_team = "A" if ctx.attack_dir["A"] == -crossed_x_sign else "B"
        attacking_team = ctx.opponent(defending_team)
        if last_team == defending_team:
            # Law 17: defender last touched -> corner to the attackers.
            return Event("ball_out", "corner", frame.frame_idx, frame.t,
                         primary_pid=frame.last_touch_pid,
                         team_in_possession=last_team, awarded_to=attacking_team,
                         features={"y": pos.y, "x": pos.x},
                         note="Ball crossed the goal line off a defender.")
        # Law 16: attacker last touched -> goal kick to the defenders.
        return Event("ball_out", "goal_kick", frame.frame_idx, frame.t,
                     primary_pid=frame.last_touch_pid,
                     team_in_possession=last_team, awarded_to=defending_team,
                     features={"y": pos.y, "x": pos.x},
                     note="Ball crossed the goal line off an attacker.")
    return None


# --- Kicks (ball played by a player) ---------------------------------------

def _detect_kicks(frames: list, ctx: MatchContext, accel_thresh: float = 6.0) -> list:
    """A kick = sharp change in ball velocity, attributed to the nearest player."""
    events = []
    for i in range(1, len(frames) - 1):
        prev, cur = frames[i - 1], frames[i]
        dv = (cur.ball.vel - prev.ball.vel).norm()
        dt = max(cur.t - prev.t, 1e-6)
        accel = dv / dt
        if accel < accel_thresh:
            continue
        if not cur.players:          # nobody visible this frame (real footage)
            continue
        nearest = min(cur.players, key=lambda p: dist(p.pos, cur.ball.pos))
        if dist(nearest.pos, cur.ball.pos) > 2.5:
            continue  # nobody close enough to have played it
        events.append(Event("kick", None, cur.frame_idx, cur.t,
                            primary_pid=nearest.pid,
                            team_in_possession=nearest.team,
                            features={"accel": round(accel, 2)},
                            note=f"Ball played by #{nearest.pid} ({nearest.team})."))
    return events


# --- Challenges (foul / handball candidates) -------------------------------

def _detect_challenges(frames: list, contact_radius: float = 1.2,
                       debounce_s: float = 2.0, debounce_m: float = 3.0) -> list:
    """Flag frames where two opponents are in close contact near the ball.

    This only *locates* a possible duel. Whether it is a foul is decided later
    by comparison with historical cases -- see casebank.py / decision.py.

    Dedup is by pid pairing AND by time/place: real trackers reshuffle ids, so
    the same physical duel would otherwise re-fire every few frames under new
    pids. A duel within debounce_s seconds and debounce_m metres of an already
    reported one is considered the same incident.
    """
    events = []
    seen = set()
    recent = []          # (t, midpoint) of reported duels
    for fr in frames:
        for i, a in enumerate(fr.players):
            for b in fr.players[i + 1:]:
                if a.team == b.team:
                    continue
                if dist(a.pos, b.pos) > contact_radius:
                    continue
                key = tuple(sorted((a.pid, b.pid)))
                if key in seen:
                    continue  # one event per duel pairing
                mid = Vec2((a.pos.x + b.pos.x) / 2.0, (a.pos.y + b.pos.y) / 2.0)
                if any(fr.t - t0 <= debounce_s and dist(mid, m0) <= debounce_m
                       for t0, m0 in recent):
                    continue  # same incident, re-keyed by an id switch
                seen.add(key)
                recent.append((fr.t, mid))
                ball_prox = min(dist(fr.ball.pos, a.pos), dist(fr.ball.pos, b.pos))
                closing = (a.vel - b.vel).norm()
                # The faster player into the duel is treated as the challenger;
                # if it is judged a foul, the free kick goes to the other team.
                aggressor, victim = (a, b) if a.vel.norm() >= b.vel.norm() else (b, a)
                events.append(Event(
                    "challenge", None, fr.frame_idx, fr.t,
                    primary_pid=aggressor.pid, secondary_pid=victim.pid,
                    aggressor_team=aggressor.team, victim_team=victim.team,
                    features={
                        "closing_speed": round(closing, 2),
                        "ball_proximity_m": round(ball_prox, 2),
                        "separation_m": round(dist(a.pos, b.pos), 2),
                    },
                    note=f"Duel between #{aggressor.pid} ({aggressor.team}) and "
                         f"#{victim.pid} ({victim.team})."))
    return events


def detect_events(frames: list, ctx: MatchContext) -> list:
    """Run all detectors over a clip and return events in time order."""
    events: list = []
    for fr in frames:
        out = _classify_ball_out(fr, ctx)
        if out is not None:
            events.append(out)
            break  # first out-of-play moment ends this passage of play
    events.extend(_detect_kicks(frames, ctx))
    events.extend(_detect_challenges(frames))
    events.sort(key=lambda e: e.frame_idx)
    return events
