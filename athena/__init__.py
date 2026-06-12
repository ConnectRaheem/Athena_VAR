"""ATHENA -- AI-powered Referee Decision Support System (proof of concept).

A two-layer prototype:

  * a pure-Python decision core (geometry, Laws of the Game, historical
    case-based reasoning) that runs with no dependencies, and
  * an optional YOLO/OpenCV perception layer for real broadcast footage.

See README.md for what is real vs. placeholder, and docs/ for rules, data
sourcing, and the roadmap to the full system.
"""

__version__ = "0.1.0"

from .core import (
    Vec2, Player, BallState, FrameState, MatchContext,
    PITCH_LENGTH, PITCH_WIDTH,
)
from .casebank import CaseBank
from .pipeline import analyze
from .decision import DecisionReport

__all__ = [
    "Vec2", "Player", "BallState", "FrameState", "MatchContext",
    "PITCH_LENGTH", "PITCH_WIDTH", "CaseBank", "analyze", "DecisionReport",
    "__version__",
]
