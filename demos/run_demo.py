#!/usr/bin/env python3
"""ATHENA zero-dependency demo.

Runs every synthetic scenario through the full pipeline
(perception -> events -> decision) and prints the decision-support report.

    python3 demos/run_demo.py
    python3 demos/run_demo.py offside_tight foul_reckless   # only named scenarios

No third-party dependencies: everything here is pure standard-library Python and
hand-authored pitch coordinates. The YOLO perception backend (real broadcast
video) is a separate, optional path -- see docs/ARCHITECTURE.md.
"""

from __future__ import annotations

import os
import sys

# Make the repo root importable whether run from root or from demos/.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from athena import CaseBank, MatchContext, analyze
from athena.perception import fill_velocities
from scenarios import all_scenarios

CASES_PATH = os.path.join(ROOT, "data", "cases.json")

BANNER = "=" * 72


def run(selected: list | None = None) -> int:
    bank = CaseBank.load(CASES_PATH)
    ctx = MatchContext()
    scenarios = all_scenarios()
    if selected:
        wanted = set(selected)
        scenarios = [s for s in scenarios if s.name in wanted]
        missing = wanted - {s.name for s in scenarios}
        if missing:
            print(f"Unknown scenario(s): {', '.join(sorted(missing))}", file=sys.stderr)
            return 2

    print(BANNER)
    print("ATHENA -- AI-powered Referee Decision Support (proof of concept)")
    print(f"Loaded {len(bank.cases)} historical cases from data/cases.json")
    print(BANNER)

    total_reports = 0
    for sc in scenarios:
        # The perception step: real backends produce velocities; the synthetic
        # frames carry positions only, so we finite-difference them here.
        fill_velocities(sc.frames)
        reports = analyze(sc.frames, ctx, bank, queries=sc.queries)
        total_reports += len(reports)

        print(f"\nSCENARIO: {sc.name}")
        print(f"  {sc.description}")
        print(f"  Expected: {sc.expect}")
        if not reports:
            print("  (no situation recognised)")
        for rep in reports:
            print()
            print(rep.render())
    print(f"\n{BANNER}")
    print(f"{len(scenarios)} scenario(s), {total_reports} decision report(s).")
    print(BANNER)
    return 0


if __name__ == "__main__":
    raise SystemExit(run(sys.argv[1:] or None))
