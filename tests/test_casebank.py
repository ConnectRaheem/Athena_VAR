"""Case-bank kNN retrieval over the shipped data/cases.json."""

import os
import unittest

from athena.casebank import CaseBank

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASES_PATH = os.path.join(ROOT, "data", "cases.json")


class TestRetrieval(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = CaseBank.load(CASES_PATH)

    def test_loads_cases(self):
        self.assertGreater(len(self.bank.cases), 0)

    def test_fast_challenge_retrieves_fouls(self):
        q = {"closing_speed": 7.0, "ball_proximity_m": 0.4, "separation_m": 1.2}
        ret = self.bank.retrieve("foul", q, k=3)
        self.assertEqual(ret.n_similar, 3)
        top = max(ret.probabilities, key=ret.probabilities.get)
        self.assertEqual(top, "foul")
        self.assertEqual(ret.agreement, 1.0)

    def test_slow_challenge_retrieves_no_fouls(self):
        q = {"closing_speed": 1.8, "ball_proximity_m": 0.4, "separation_m": 1.2}
        ret = self.bank.retrieve("foul", q, k=3)
        top = max(ret.probabilities, key=ret.probabilities.get)
        self.assertEqual(top, "no_foul")

    def test_closer_cases_dominate_the_vote(self):
        # An (almost) exact match to foul-006 should make 'foul' the top label.
        q = {"closing_speed": 7.0, "ball_proximity_m": 0.40, "separation_m": 1.20}
        ret = self.bank.retrieve("foul", q, k=3)
        # foul-006 is distance ~0 -> dominates the distance-weighted vote.
        ids = [n[0] for n in ret.neighbours]
        self.assertIn("foul-006", ids)
        self.assertGreater(ret.probabilities["foul"], 0.5)

    def test_unknown_situation_type_returns_empty(self):
        ret = self.bank.retrieve("penalty", {"x": 1.0}, k=3)
        self.assertEqual(ret.n_similar, 0)
        self.assertEqual(ret.probabilities, {})

    def test_no_shared_features_is_not_retrievable(self):
        # A query that shares no feature keys with foul cases -> infinite distance.
        ret = self.bank.retrieve("foul", {"totally_unrelated": 1.0}, k=3)
        self.assertEqual(ret.n_similar, 0)


if __name__ == "__main__":
    unittest.main()
