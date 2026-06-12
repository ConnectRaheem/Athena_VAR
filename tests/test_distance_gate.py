"""Distance-gated kNN: far-away neighbours must not produce confident calls."""

import os
import unittest

from athena import CaseBank
from athena.decision import report_for_challenge, MAX_COMPARABLE_DISTANCE
from athena.events import Event

ROOT = "/Users/mc/athena"
BANK = CaseBank.load(os.path.join(ROOT, "data", "cases.json"))


def _challenge(features):
    return Event("challenge", None, 0, 0.0, aggressor_team="A", victim_team="B",
                 features=features)


class TestDistanceGate(unittest.TestCase):
    def test_absurd_features_are_inconclusive(self):
        # Noisy-perception magnitudes (e.g. closing_speed 60 m/s) -> nothing
        # in the bank is comparable -> 50/50 low, no precedent claimed.
        rep = report_for_challenge(_challenge(
            {"closing_speed": 60.0, "ball_proximity_m": 30.0, "separation_m": 1.0}), BANK)
        self.assertEqual(rep.probabilities, {"foul": 50, "no_foul": 50})
        self.assertEqual(rep.confidence, "low")
        self.assertEqual(rep.n_similar, 0)
        self.assertIn("inconclusive", rep.explanation)

    def test_genuinely_close_cases_still_confident(self):
        rep = report_for_challenge(_challenge(
            {"closing_speed": 7.0, "ball_proximity_m": 0.4, "separation_m": 1.2}), BANK)
        self.assertEqual(rep.confidence, "high")
        self.assertGreater(rep.probabilities["foul"], 50)
        self.assertEqual(rep.n_similar, 3)


if __name__ == "__main__":
    unittest.main()
