"""End-to-end: every scenario produces exactly the expected decision report.

This pins the behaviour the demo prints, so a regression in any layer
(perception -> events/offside -> case bank -> decision) is caught here.
"""

import os
import unittest

from athena import CaseBank, MatchContext, analyze
from athena.perception import fill_velocities
from scenarios import all_scenarios

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASES_PATH = os.path.join(ROOT, "data", "cases.json")

# scenario name -> (situation, top probability label, confidence, team_favored)
EXPECTED = {
    "throw_in":      ("throw_in",  "throw_in",  "high", "A"),
    "corner":        ("corner",    "corner",    "high", "A"),
    "goal_kick":     ("goal_kick", "goal_kick", "high", "B"),
    "offside_clear": ("offside",   "offside",   "high", None),
    "offside_tight": ("offside",   "offside",   "low",  None),
    "onside":        ("offside",   "onside",    "high", None),
    "foul_reckless": ("foul",      "foul",      "high", "B"),
    "challenge_fair": ("foul",     "no_foul",   "high", None),
}


def _top_label(report):
    return max(report.probabilities, key=report.probabilities.get)


class TestPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = CaseBank.load(CASES_PATH)
        cls.ctx = MatchContext()

    def _single_report(self, scenario):
        fill_velocities(scenario.frames)
        reports = analyze(scenario.frames, self.ctx, self.bank, queries=scenario.queries)
        self.assertEqual(len(reports), 1,
                         f"{scenario.name}: expected exactly one report, got {len(reports)}")
        return reports[0]

    def test_every_scenario_matches_expectation(self):
        scenarios = {s.name: s for s in all_scenarios()}
        self.assertEqual(set(scenarios), set(EXPECTED), "scenario set drifted from expectations")

        for name, (situation, top, confidence, favored) in EXPECTED.items():
            with self.subTest(scenario=name):
                rep = self._single_report(scenarios[name])
                self.assertEqual(rep.situation, situation)
                self.assertEqual(_top_label(rep), top)
                self.assertEqual(rep.confidence, confidence)
                self.assertEqual(rep.team_favored, favored)

    def test_probabilities_sum_to_100(self):
        for s in all_scenarios():
            with self.subTest(scenario=s.name):
                rep = self._single_report(s)
                self.assertAlmostEqual(sum(rep.probabilities.values()), 100, delta=1)

    def test_offside_margin_is_reported_as_evidence(self):
        scenarios = {s.name: s for s in all_scenarios()}
        rep = self._single_report(scenarios["offside_tight"])
        self.assertIn("margin_cm", rep.evidence)
        self.assertAlmostEqual(rep.evidence["margin_cm"], 8.0, delta=0.5)


if __name__ == "__main__":
    unittest.main()
