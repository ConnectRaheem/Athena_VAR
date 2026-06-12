"""Offside (Law 11) evaluation on positional data."""

import unittest

from athena.core import FrameState, Player, BallState, Vec2, MatchContext
from athena.offside import evaluate_offside


def _frame(players, ball_xy):
    return FrameState(t=0.0, frame_idx=0, players=players, ball=BallState(pos=Vec2(*ball_xy)))


def _line(second_last_x, receiver_x, receiver_y=2.0, ball_x=20.0):
    """A attacks +x; B keeper at 50, second-last defender at second_last_x."""
    players = [
        Player(1, "B", Vec2(50.0, 0.0), is_gk=True),
        Player(2, "B", Vec2(second_last_x, 10.0)),
        Player(7, "A", Vec2(receiver_x, receiver_y)),
    ]
    return _frame(players, (ball_x, 0.0))


class TestOffside(unittest.TestCase):
    def setUp(self):
        self.ctx = MatchContext()

    def test_clear_offside(self):
        res = evaluate_offside(_line(30.0, 40.0), self.ctx, "A", 7)
        self.assertTrue(res.in_offside_position)
        self.assertAlmostEqual(res.margin_cm, 1000.0, places=1)
        self.assertEqual(res.clarity, 1.0)
        self.assertEqual(res.second_last_defender_pid, 2)

    def test_tight_offside_is_low_clarity(self):
        res = evaluate_offside(_line(30.0, 30.08), self.ctx, "A", 7)
        self.assertTrue(res.in_offside_position)
        self.assertAlmostEqual(res.margin_cm, 8.0, places=1)
        self.assertLess(res.clarity, 0.25)

    def test_onside_behind_defender(self):
        res = evaluate_offside(_line(30.0, 26.0), self.ctx, "A", 7)
        self.assertFalse(res.in_offside_position)
        self.assertAlmostEqual(res.margin_cm, -400.0, places=1)
        self.assertIn("behind", res.explanation)

    def test_own_half_is_never_offside(self):
        # Receiver beyond the defender line but in their own half (x<0).
        res = evaluate_offside(_line(-10.0, -5.0, ball_x=-20.0), self.ctx, "A", 7)
        self.assertFalse(res.in_offside_position)
        self.assertIn("own half", res.explanation)

    def test_level_with_ball_is_onside(self):
        # Receiver ahead of the defender line but behind the ball.
        res = evaluate_offside(_line(20.0, 25.0, ball_x=30.0), self.ctx, "A", 7)
        self.assertFalse(res.in_offside_position)
        self.assertIn("behind the ball", res.explanation)

    def test_defaults_to_most_forward_attacker(self):
        # No receiver_pid given -> judge the most advanced attacker.
        players = [
            Player(1, "B", Vec2(50.0, 0.0), is_gk=True),
            Player(2, "B", Vec2(30.0, 10.0)),
            Player(7, "A", Vec2(40.0, 2.0)),
            Player(8, "A", Vec2(15.0, -3.0)),
        ]
        res = evaluate_offside(_frame(players, (20.0, 0.0)), self.ctx, "A", None)
        self.assertEqual(res.receiver_pid, 7)
        self.assertTrue(res.in_offside_position)


if __name__ == "__main__":
    unittest.main()
