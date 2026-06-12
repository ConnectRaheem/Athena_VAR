"""Historical case bank + k-nearest-neighbour retrieval.

This is the "compare the live situation with similar historical decisions"
component (objective #4). It is a genuine, if simple, instance-based ML model:

  * each historical case is a labelled feature vector (situation_type, features,
    decision, team_favored);
  * a live event is turned into the same features;
  * we retrieve the k closest cases of the same situation type (weighted
    Euclidean distance over shared features);
  * neighbour labels are aggregated into a probability distribution, and the
    spread of the neighbourhood gives a confidence level.

Pure standard library -- no sklearn needed. Swap this for a learned classifier
(or a vector index over embeddings) without changing decision.py.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass


@dataclass
class Retrieval:
    n_similar: int
    probabilities: dict          # label -> 0..1
    team_favored: str | None
    neighbours: list             # [(case_id, distance, decision)]
    agreement: float             # 0..1 fraction agreeing with the top label


class CaseBank:
    def __init__(self, cases: list):
        self.cases = cases

    @classmethod
    def load(cls, path: str) -> "CaseBank":
        with open(path) as f:
            data = json.load(f)
        return cls(data["cases"])

    # Per-feature weights let domain knowledge shape the distance metric.
    DEFAULT_WEIGHTS = {
        "closing_speed": 1.0,
        "ball_proximity_m": 1.5,
        "contact_zone": 2.0,
        "from_behind": 1.5,
        "studs_up": 1.5,
        "defender_last_touch": 1.0,
        "arm_distance_from_body": 2.0,
        "ball_to_arm_dist_m": 1.5,
    }

    def _distance(self, qf: dict, cf: dict) -> float:
        shared = set(qf) & set(cf)
        if not shared:
            return float("inf")
        total = 0.0
        for k in shared:
            w = self.DEFAULT_WEIGHTS.get(k, 1.0)
            total += w * (float(qf[k]) - float(cf[k])) ** 2
        return math.sqrt(total / len(shared))

    def retrieve(self, situation_type: str, features: dict, k: int = 3) -> Retrieval:
        pool = [c for c in self.cases if c["situation_type"] == situation_type]
        scored = sorted(
            ((self._distance(features, c["features"]), c) for c in pool),
            key=lambda t: t[0],
        )
        neighbours = [t for t in scored if math.isfinite(t[0])][:k]

        if not neighbours:
            return Retrieval(0, {}, None, [], 0.0)

        # Distance-weighted vote (closer cases count more).
        label_w: dict = {}
        team_w: dict = {}
        for d, c in neighbours:
            weight = 1.0 / (1.0 + d)
            label_w[c["decision"]] = label_w.get(c["decision"], 0.0) + weight
            if c.get("team_favored"):
                team_w[c["team_favored"]] = team_w.get(c["team_favored"], 0.0) + weight

        total = sum(label_w.values()) or 1.0
        probs = {lbl: w / total for lbl, w in label_w.items()}
        top_label = max(probs, key=probs.get)
        agreement = sum(1 for _, c in neighbours if c["decision"] == top_label) / len(neighbours)
        team_favored = max(team_w, key=team_w.get) if team_w else None

        return Retrieval(
            n_similar=len(neighbours),
            probabilities=probs,
            team_favored=team_favored,
            neighbours=[(c["id"], round(d, 3), c["decision"]) for d, c in neighbours],
            agreement=agreement,
        )
