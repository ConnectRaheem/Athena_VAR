"""Pitch geometry and match-context invariants."""

import unittest

from athena.core import (
    Vec2, dist, MatchContext,
    crossed_touchline, crossed_goal_line, is_between_posts,
    HALF_LENGTH, HALF_WIDTH, GOAL_HALF,
)


class TestVec2(unittest.TestCase):
    def test_arithmetic_and_norm(self):
        a, b = Vec2(3.0, 4.0), Vec2(0.0, 0.0)
        self.assertEqual((a - b).norm(), 5.0)
        self.assertEqual((a + a).x, 6.0)
        self.assertEqual(a.scale(2.0).y, 8.0)
        self.assertEqual(dist(a, b), 5.0)


class TestBoundaries(unittest.TestCase):
    def test_touchline(self):
        self.assertTrue(crossed_touchline(Vec2(0.0, HALF_WIDTH + 0.1)))
        self.assertFalse(crossed_touchline(Vec2(0.0, HALF_WIDTH - 0.1)))

    def test_goal_line(self):
        self.assertTrue(crossed_goal_line(Vec2(HALF_LENGTH + 0.1, 0.0)))
        self.assertFalse(crossed_goal_line(Vec2(HALF_LENGTH - 0.1, 0.0)))

    def test_between_posts(self):
        self.assertTrue(is_between_posts(Vec2(HALF_LENGTH + 1, GOAL_HALF - 0.1)))
        self.assertFalse(is_between_posts(Vec2(HALF_LENGTH + 1, GOAL_HALF + 0.1)))


class TestMatchContext(unittest.TestCase):
    def setUp(self):
        self.ctx = MatchContext()

    def test_opponent(self):
        self.assertEqual(self.ctx.opponent("A"), "B")
        self.assertEqual(self.ctx.opponent("B"), "A")

    def test_attack_directions_are_opposed(self):
        self.assertEqual(self.ctx.attacking_sign("A"), +1)
        self.assertEqual(self.ctx.attacking_sign("B"), -1)

    def test_each_team_defends_the_far_goal(self):
        # A attacks +x, so A defends the -x goal line and vice versa.
        self.assertEqual(self.ctx.defends_goal_at_x("A"), -HALF_LENGTH)
        self.assertEqual(self.ctx.defends_goal_at_x("B"), +HALF_LENGTH)


if __name__ == "__main__":
    unittest.main()
