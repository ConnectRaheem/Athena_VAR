"""Synthetic match scenarios, authored directly in pitch coordinates.

Each scenario is a short stream of FrameState plus the situation we want ATHENA
to reason about. They are the zero-dependency stand-in for the perception layer:
no video, no homography -- just hand-placed players and a ball that exercise one
decision path each.

Coordinate reminder (see athena/core.py): origin at the centre spot, x runs goal
to goal in [-52.5, +52.5], y runs touchline to touchline in [-34, +34]. With the
default MatchContext, team A attacks +x and team B attacks -x.

Velocities are left at zero here; the consumer (the demo / the tests) calls
athena.perception.fill_velocities() to finite-difference them, exactly as the
real perception backend does before handing frames to the pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from athena.core import FrameState, Player, BallState, Vec2

DT = 0.04  # 25 fps


@dataclass
class Scenario:
    name: str
    description: str
    frames: list                       # list[FrameState]
    queries: list = field(default_factory=list)
    expect: str = ""                   # plain-language expected outcome


def _frame(idx, players, ball_xy, ball_z=0.0, last_team=None, last_pid=None):
    return FrameState(
        t=round(idx * DT, 4),
        frame_idx=idx,
        players=players,
        ball=BallState(pos=Vec2(*ball_xy), z=ball_z),
        last_touch_team=last_team,
        last_touch_pid=last_pid,
    )


# --- Out-of-play restarts (deterministic geometry) --------------------------

def throw_in() -> Scenario:
    """Ball last touched by B rolls over the touchline -> throw-in to A."""
    def players():
        return [Player(7, "A", Vec2(4.0, 18.0)), Player(9, "B", Vec2(5.0, 31.0))]
    frames = [
        _frame(0, players(), (5.0, 30.0), last_team="B", last_pid=9),
        _frame(1, players(), (5.0, 33.0), last_team="B", last_pid=9),
        _frame(2, players(), (5.0, 35.5), last_team="B", last_pid=9),
    ]
    return Scenario(
        "throw_in",
        "Ball crosses the touchline at y>34, last touched by team B.",
        frames,
        expect="throw_in, awarded to Team A (Law 15), high confidence.",
    )


def corner() -> Scenario:
    """Ball last touched by a defender (B) crosses B's goal line -> corner to A."""
    def players():
        return [Player(7, "A", Vec2(48.0, 8.0)), Player(4, "B", Vec2(51.0, 9.0))]
    frames = [
        _frame(0, players(), (50.0, 8.0), last_team="B", last_pid=4),
        _frame(1, players(), (52.0, 9.0), last_team="B", last_pid=4),
        _frame(2, players(), (53.0, 10.0), last_team="B", last_pid=4),
    ]
    return Scenario(
        "corner",
        "Ball crosses the +x goal line (y=10, not between posts) off defender B.",
        frames,
        expect="corner, awarded to Team A (Law 17), high confidence.",
    )


def goal_kick() -> Scenario:
    """Ball last touched by an attacker (A) crosses B's goal line -> goal kick to B."""
    def players():
        return [Player(7, "A", Vec2(50.0, -8.0)), Player(4, "B", Vec2(49.0, -6.0))]
    frames = [
        _frame(0, players(), (50.0, -8.0), last_team="A", last_pid=7),
        _frame(1, players(), (52.0, -9.0), last_team="A", last_pid=7),
        _frame(2, players(), (53.5, -10.0), last_team="A", last_pid=7),
    ]
    return Scenario(
        "goal_kick",
        "Ball crosses the +x goal line (y=-10, not between posts) off attacker A.",
        frames,
        expect="goal_kick, awarded to Team B (Law 16), high confidence.",
    )


# --- Offside (Law 11) at the moment the ball is played ----------------------

def _offside_frame(receiver_x, receiver_y, second_last_x):
    """One frame: A attacks +x; B keeper deep, B back line at second_last_x."""
    # The offside line is defined by the defender's x only, so we keep the
    # second-last defender wide of the receiver in y -- otherwise a receiver who
    # is level in x would also trip the (separate) close-contact duel detector.
    players = [
        Player(1, "B", Vec2(50.0, 0.0), is_gk=True),   # keeper (last defender)
        Player(2, "B", Vec2(second_last_x, 10.0)),      # second-last defender
        Player(3, "B", Vec2(second_last_x - 2.0, -9.0)),
        Player(6, "A", Vec2(10.0, -5.0)),
        Player(7, "A", Vec2(receiver_x, receiver_y)),    # the receiver in question
    ]
    return _frame(0, players, (20.0, 0.0))


def offside_clear() -> Scenario:
    frames = [_offside_frame(receiver_x=40.0, receiver_y=4.0, second_last_x=30.0)]
    return Scenario(
        "offside_clear",
        "A passes to #7 standing 10 m beyond the second-last defender.",
        frames,
        queries=[{"type": "offside", "frame_idx": 0, "attacking_team": "A", "receiver_pid": 7}],
        expect="offside ~100%, high confidence (margin +1000 cm).",
    )


def offside_tight() -> Scenario:
    frames = [_offside_frame(receiver_x=30.08, receiver_y=2.0, second_last_x=30.0)]
    return Scenario(
        "offside_tight",
        "A passes to #7 just 8 cm beyond the second-last defender -- a line call.",
        frames,
        queries=[{"type": "offside", "frame_idx": 0, "attacking_team": "A", "receiver_pid": 7}],
        expect="offside-leaning but LOW confidence (margin +8 cm, subjective).",
    )


def onside() -> Scenario:
    frames = [_offside_frame(receiver_x=26.0, receiver_y=2.0, second_last_x=30.0)]
    return Scenario(
        "onside",
        "A passes to #7 standing 4 m behind the second-last defender.",
        frames,
        queries=[{"type": "offside", "frame_idx": 0, "attacking_team": "A", "receiver_pid": 7}],
        expect="onside ~100%, high confidence (margin -400 cm).",
    )


# --- Challenges (foul candidates -> case-bank probability) ------------------

def _closing_challenge(name, description, speed, expect, defender_x=10.0, ball_x=9.2):
    """A6 (team A) closes on a stationary B3 at `speed` m/s near the ball.

    Positions are laid out so the first frame inside the 1.2 m contact radius
    carries exactly `speed` as the closing velocity (after fill_velocities).
    """
    step = speed * DT
    start = defender_x - 1.2 - 3 * step    # ~3 frames of run-up before contact
    frames = []
    for i in range(6):
        ax = start + i * step
        players = [
            Player(6, "A", Vec2(round(ax, 4), 0.0)),
            Player(3, "B", Vec2(defender_x, 0.0)),
            Player(7, "A", Vec2(-20.0, 20.0)),     # far away: no extra duel
            Player(1, "B", Vec2(50.0, 0.0), is_gk=True),
        ]
        frames.append(_frame(i, players, (ball_x, 0.0)))
    return Scenario(name, description, frames, expect=expect)


def foul_reckless() -> Scenario:
    return _closing_challenge(
        "foul_reckless",
        "A6 sprints (~7 m/s) into a stationary defender B3 with the ball at his feet.",
        speed=7.0,
        expect="foul ~100%, high confidence, free kick to Team B (the victim).",
    )


def challenge_fair() -> Scenario:
    return _closing_challenge(
        "challenge_fair",
        "A6 arrives slowly (~1.8 m/s) into B3 -- minimal contact, plays the ball.",
        speed=1.8,
        expect="no_foul ~100%, high confidence: play on.",
    )


def all_scenarios() -> list:
    """Every scenario, in a sensible demo order."""
    return [
        throw_in(),
        corner(),
        goal_kick(),
        offside_clear(),
        offside_tight(),
        onside(),
        foul_reckless(),
        challenge_fair(),
    ]
