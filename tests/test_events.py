"""Event detection: out-of-play classification, kicks, and duels."""

import unittest

from athena.core import FrameState, Player, BallState, Vec2, MatchContext
from athena.events import detect_events, _detect_kicks, _detect_challenges
from athena.perception import fill_velocities

DT = 0.04


def _frame(idx, players, ball_xy, last_team=None, last_pid=None):
    return FrameState(t=idx * DT, frame_idx=idx, players=players,
                      ball=BallState(pos=Vec2(*ball_xy)),
                      last_touch_team=last_team, last_touch_pid=last_pid)


def _far_players():
    return [Player(7, "A", Vec2(0.0, 0.0)), Player(9, "B", Vec2(5.0, 20.0))]


class TestOutOfPlay(unittest.TestCase):
    def setUp(self):
        self.ctx = MatchContext()

    def _first_out(self, frames):
        outs = [e for e in detect_events(frames, self.ctx) if e.kind == "ball_out"]
        self.assertTrue(outs, "expected a ball_out event")
        return outs[0]

    def test_throw_in_to_opponents_of_last_touch(self):
        frames = [
            _frame(0, _far_players(), (5.0, 30.0), last_team="B", last_pid=9),
            _frame(1, _far_players(), (5.0, 35.5), last_team="B", last_pid=9),
        ]
        ev = self._first_out(frames)
        self.assertEqual(ev.subtype, "throw_in")
        self.assertEqual(ev.awarded_to, "A")

    def test_corner_when_defender_last_touched(self):
        frames = [
            _frame(0, _far_players(), (52.0, 9.0), last_team="B", last_pid=4),
            _frame(1, _far_players(), (53.0, 10.0), last_team="B", last_pid=4),
        ]
        ev = self._first_out(frames)
        self.assertEqual(ev.subtype, "corner")
        self.assertEqual(ev.awarded_to, "A")

    def test_goal_kick_when_attacker_last_touched(self):
        frames = [
            _frame(0, _far_players(), (52.0, -9.0), last_team="A", last_pid=7),
            _frame(1, _far_players(), (53.5, -10.0), last_team="A", last_pid=7),
        ]
        ev = self._first_out(frames)
        self.assertEqual(ev.subtype, "goal_kick")
        self.assertEqual(ev.awarded_to, "B")

    def test_ball_between_posts_is_goal_not_corner(self):
        frames = [_frame(0, _far_players(), (53.0, 1.0), last_team="B", last_pid=4)]
        ev = self._first_out(frames)
        self.assertEqual(ev.subtype, "goal")


class TestKicks(unittest.TestCase):
    def test_velocity_spike_near_a_player_is_a_kick(self):
        players = lambda: [Player(7, "A", Vec2(2.0, 0.0))]
        frames = [
            _frame(0, players(), (0.0, 0.0)),
            _frame(1, players(), (0.0, 0.0)),
            _frame(2, players(), (2.0, 0.0)),     # sudden launch
            _frame(3, players(), (4.0, 0.0)),
        ]
        fill_velocities(frames)
        kicks = _detect_kicks(frames, MatchContext())
        self.assertTrue(kicks)
        self.assertEqual(kicks[0].team_in_possession, "A")
        self.assertEqual(kicks[0].primary_pid, 7)


class TestChallenges(unittest.TestCase):
    def test_high_speed_duel_features_and_victim(self):
        # A6 closes on a stationary B3 at ~7 m/s with the ball nearby.
        speed, defender_x, ball_x = 7.0, 10.0, 9.2
        step = speed * DT
        start = defender_x - 1.2 - 3 * step
        frames = []
        for i in range(6):
            players = [
                Player(6, "A", Vec2(start + i * step, 0.0)),
                Player(3, "B", Vec2(defender_x, 0.0)),
            ]
            frames.append(_frame(i, players, (ball_x, 0.0)))
        fill_velocities(frames)

        duels = _detect_challenges(frames)
        self.assertEqual(len(duels), 1, "one event per duel pairing")
        ev = duels[0]
        # The faster player (A6) is the challenger; B3 would get the free kick.
        self.assertEqual(ev.aggressor_team, "A")
        self.assertEqual(ev.victim_team, "B")
        self.assertAlmostEqual(ev.features["closing_speed"], 7.0, places=1)
        # The detector fires when separation is within (<=) the 1.2 m radius.
        self.assertLessEqual(ev.features["separation_m"], 1.2)

    def test_teammates_do_not_form_a_duel(self):
        players = lambda: [Player(6, "A", Vec2(0.0, 0.0)), Player(8, "A", Vec2(0.3, 0.0))]
        frames = [_frame(i, players(), (0.2, 0.0)) for i in range(3)]
        fill_velocities(frames)
        self.assertEqual(_detect_challenges(frames), [])


class TestDedupePlayers(unittest.TestCase):
    def test_duplicate_detection_is_dropped(self):
        from athena.perception import dedupe_players
        players = [
            Player(0, "A", Vec2(-29.7, -18.4)),
            Player(1, "A", Vec2(-29.4, -17.9)),   # same person, second box
            Player(2, "A", Vec2(-26.5, -5.3)),
        ]
        kept = dedupe_players(players, min_sep=0.7)
        self.assertEqual([p.pid for p in kept], [0, 2])

    def test_distinct_players_survive(self):
        from athena.perception import dedupe_players
        players = [Player(i, "A", Vec2(float(i), 0.0)) for i in range(5)]
        self.assertEqual(len(dedupe_players(players, min_sep=0.7)), 5)


if __name__ == "__main__":
    unittest.main()
