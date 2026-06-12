"""ATHENA core data model and pitch geometry.

Pure standard-library Python (no numpy) so the decision pipeline runs on a bare
interpreter. All positions are expressed in PITCH coordinates (metres), with the
origin at the centre spot:

        y = +34  (top touchline)
            ^
            |
  x=-52.5   |   x=+52.5
  (left   --+-->  (right
   goal)    |      goal)
            |
        y = -34  (bottom touchline)

  * x runs goal-line to goal-line  (length), range [-52.5, +52.5]
  * y runs touchline to touchline  (width),  range [-34.0, +34.0]
  * Goals are centred on y = 0, 7.32 m wide -> posts at y = +/-3.66, at x = +/-52.5

In a real broadcast pipeline these pitch coordinates come from applying a
homography (camera calibration) to pixel detections. In the synthetic scenarios
we author them directly. See docs/ARCHITECTURE.md.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

# --- Pitch model (IFAB standard pitch) -------------------------------------
PITCH_LENGTH = 105.0          # along x (goal to goal)
PITCH_WIDTH = 68.0            # along y (touchline to touchline)
HALF_LENGTH = PITCH_LENGTH / 2.0   # 52.5
HALF_WIDTH = PITCH_WIDTH / 2.0     # 34.0
GOAL_WIDTH = 7.32
GOAL_HALF = GOAL_WIDTH / 2.0       # 3.66


@dataclass(frozen=True)
class Vec2:
    x: float
    y: float

    def __sub__(self, o: "Vec2") -> "Vec2":
        return Vec2(self.x - o.x, self.y - o.y)

    def __add__(self, o: "Vec2") -> "Vec2":
        return Vec2(self.x + o.x, self.y + o.y)

    def scale(self, k: float) -> "Vec2":
        return Vec2(self.x * k, self.y * k)

    def norm(self) -> float:
        return math.hypot(self.x, self.y)


def dist(a: Vec2, b: Vec2) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)


@dataclass
class Player:
    pid: int
    team: str                      # "A" or "B"
    pos: Vec2
    vel: Vec2 = Vec2(0.0, 0.0)     # m/s
    is_gk: bool = False
    box: tuple | None = None       # source-image pixel box (x1,y1,x2,y2), if any


@dataclass
class BallState:
    pos: Vec2
    vel: Vec2 = Vec2(0.0, 0.0)     # m/s in the pitch plane
    z: float = 0.0                 # height above pitch (m); 0 = on the ground
    box: tuple | None = None       # source-image pixel box, if detected


@dataclass
class FrameState:
    """A single synchronised time-step of the match."""
    t: float                       # seconds since clip start
    frame_idx: int
    players: list                  # list[Player]
    ball: BallState
    last_touch_team: str | None = None
    last_touch_pid: int | None = None

    def team(self, name: str) -> list:
        return [p for p in self.players if p.team == name]

    def player(self, pid: int) -> Player | None:
        for p in self.players:
            if p.pid == pid:
                return p
        return None


@dataclass
class MatchContext:
    """Static facts about the match needed to interpret geometry."""
    teams: tuple = ("A", "B")
    # Sign of the x-direction each team attacks toward (+1 -> toward +x goal).
    attack_dir: dict = field(default_factory=lambda: {"A": +1, "B": -1})

    def attacking_sign(self, team: str) -> int:
        return self.attack_dir[team]

    def opponent(self, team: str) -> str:
        return self.teams[1] if team == self.teams[0] else self.teams[0]

    def defends_goal_at_x(self, team: str) -> float:
        """Which goal line (x value) this team defends."""
        return -HALF_LENGTH * self.attack_dir[team]


# --- Boundary helpers -------------------------------------------------------

def on_pitch(pos: Vec2, slack: float = 0.0) -> bool:
    """Is this position on the playing surface (within `slack` metres of it)?"""
    return abs(pos.x) <= HALF_LENGTH + slack and abs(pos.y) <= HALF_WIDTH + slack


def crossed_touchline(pos: Vec2) -> bool:
    return abs(pos.y) > HALF_WIDTH


def crossed_goal_line(pos: Vec2) -> bool:
    return abs(pos.x) > HALF_LENGTH


def is_between_posts(pos: Vec2) -> bool:
    return abs(pos.y) < GOAL_HALF
