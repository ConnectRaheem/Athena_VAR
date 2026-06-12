"""analyze(auto_offside=True): kicks become offside checks, with debounce."""

import os
import unittest

from athena import CaseBank, MatchContext, analyze
from athena.core import FrameState, Player, BallState, Vec2
from athena.perception import fill_velocities

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BANK = CaseBank.load(os.path.join(ROOT, "data", "cases.json"))

DT = 0.04


def _kick_with_runner(receiver_x):
    """A8 kicks the ball at frame 2; A7 waits at receiver_x vs a line at x=30.

    Four B defenders: auto-offside requires a visible defensive line (>=4
    defenders) before it will judge Law 11. The second-last defender (the
    line) is #2 at x=30; #3/#4 sit behind the line.
    """
    def players():
        return [
            Player(1, "B", Vec2(50.0, 0.0), is_gk=True),
            Player(2, "B", Vec2(30.0, 12.0)),
            Player(3, "B", Vec2(20.0, -8.0)),
            Player(4, "B", Vec2(15.0, 6.0)),
            Player(7, "A", Vec2(receiver_x, 2.0)),     # judged attacker (most fwd)
            Player(8, "A", Vec2(2.0, 0.0)),            # the kicker, near the ball
        ]
    frames = []
    ball_x = [0.0, 0.0, 0.0, 2.0, 4.0, 6.0]            # launches between f2 and f3
    for i, bx in enumerate(ball_x):
        frames.append(FrameState(t=i * DT, frame_idx=i, players=players(),
                                 ball=BallState(pos=Vec2(bx, 0.0))))
    fill_velocities(frames)
    return frames


class TestAutoOffside(unittest.TestCase):
    def setUp(self):
        self.ctx = MatchContext()

    def test_kick_triggers_offside_report(self):
        reports = analyze(_kick_with_runner(40.0), self.ctx, BANK, auto_offside=True)
        offsides = [r for r in reports if r.situation == "offside"]
        self.assertEqual(len(offsides), 1)
        self.assertEqual(max(offsides[0].probabilities,
                             key=offsides[0].probabilities.get), "offside")
        self.assertEqual(offsides[0].evidence["receiver_pid"], 7)

    def test_onside_runner_reports_onside(self):
        reports = analyze(_kick_with_runner(25.0), self.ctx, BANK, auto_offside=True)
        offsides = [r for r in reports if r.situation == "offside"]
        self.assertEqual(len(offsides), 1)
        self.assertEqual(max(offsides[0].probabilities,
                             key=offsides[0].probabilities.get), "onside")

    def test_debounce_collapses_a_dribble_to_one_check(self):
        # Consecutive accelerations by the same team inside the window -> 1 report.
        frames = _kick_with_runner(40.0)
        reports = analyze(frames, self.ctx, BANK, auto_offside=True,
                          offside_debounce_s=10.0)
        self.assertEqual(len([r for r in reports if r.situation == "offside"]), 1)

    def test_default_off_changes_nothing(self):
        reports = analyze(_kick_with_runner(40.0), self.ctx, BANK)
        self.assertEqual([r for r in reports if r.situation == "offside"], [])


if __name__ == "__main__":
    unittest.main()
