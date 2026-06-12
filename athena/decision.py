"""Fuse geometry + case bank into an ATHENA decision-support report.

Two regimes:

  * Deterministic situations (offside / throw-in / corner / goal-kick) are
    decided by the Laws given the geometry. The case bank only modulates the
    *confidence* (a 2 cm offside margin is "subjective" even if the maths says
    offside).
  * Subjective situations (foul / handball) get their probability distribution
    straight from the historical neighbourhood.

Every report is explainable: it names the Law, the criterion, and the evidence.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .casebank import CaseBank, Retrieval
from .events import Event
from .offside import OffsideResult
from .rules import law_for


@dataclass
class DecisionReport:
    situation: str                    # e.g. "offside", "throw_in", "foul"
    law: str
    probabilities: dict               # label -> 0..100 (%)
    confidence: str                   # "low" | "medium" | "high"
    team_favored: str | None
    n_similar: int
    explanation: str
    evidence: dict = field(default_factory=dict)
    frame_idx: int | None = None      # frame of the underlying event, if known

    def render(self) -> str:
        lines = [f"  Situation        : {self.situation}  ({self.law})"]
        for label, pct in sorted(self.probabilities.items(), key=lambda t: -t[1]):
            lines.append(f"  {label:16} : {pct:5.0f}%")
        lines.append(f"  Decision confidence : {self.confidence}")
        if self.team_favored:
            lines.append(f"  Likely in favour of : Team {self.team_favored}")
        lines.append(f"  Similar historical situations found : {self.n_similar}")
        lines.append(f"  Reasoning        : {self.explanation}")
        return "\n".join(lines)


def _confidence_from(clarity: float) -> str:
    if clarity < 0.25:
        return "low"
    if clarity < 0.6:
        return "medium"
    return "high"


def report_for_offside(off: OffsideResult) -> DecisionReport:
    law = law_for("offside")
    p_off = 100.0 if off.in_offside_position else 0.0
    # Near the line, soften the probabilities toward 50/50 to signal subjectivity.
    if off.clarity < 0.25:
        edge = (1.0 - off.clarity) * 40.0   # up to 40% pulled toward the other side
        if off.in_offside_position:
            p_off, p_on = 100 - edge, edge
        else:
            p_off, p_on = edge, 100 - edge
    else:
        p_on = 100.0 - p_off
    confidence = _confidence_from(off.clarity)
    return DecisionReport(
        situation="offside",
        law=law["law"],
        probabilities={"offside": round(p_off), "onside": round(p_on)},
        confidence=confidence,
        team_favored=None,
        n_similar=0,
        explanation=off.explanation + f"  Margin clarity={off.clarity:.2f}.",
        evidence={
            "margin_cm": round(off.margin_cm, 1),
            "receiver_pid": off.receiver_pid,
            "second_last_defender_pid": off.second_last_defender_pid,
        },
    )


def report_for_restart(event: Event) -> DecisionReport:
    """Throw-in / corner / goal-kick: deterministic by the Laws."""
    law = law_for(event.subtype)
    return DecisionReport(
        situation=event.subtype,
        law=law["law"],
        probabilities={event.subtype: 100},
        confidence="high",
        team_favored=event.awarded_to,
        n_similar=0,
        explanation=law["criterion"] + "  " + event.note,
        evidence=event.features,
    )


# A neighbour further than this (weighted feature distance) is not genuinely
# comparable -- it is merely the least-dissimilar case in the bank. Real
# comparable situations in the bank match at distances well under 1; noisy
# perception (e.g. jittery velocities from raw video) produces distances in
# the tens, which must not masquerade as confident precedent.
MAX_COMPARABLE_DISTANCE = 8.0


def report_for_challenge(event: Event, bank: CaseBank, k: int = 3) -> DecisionReport:
    """Foul candidate -> probability from comparable historical decisions."""
    law = law_for("foul")
    ret: Retrieval = bank.retrieve("foul", event.features, k=k)

    duel = {"aggressor_pid": event.primary_pid, "victim_pid": event.secondary_pid}

    nearest = ret.neighbours[0][1] if ret.neighbours else None
    if ret.n_similar == 0 or nearest > MAX_COMPARABLE_DISTANCE:
        why = ("No comparable historical cases found; treat as inconclusive."
               if ret.n_similar == 0 else
               f"Nearest historical case is at distance {nearest:.1f} "
               f"(> {MAX_COMPARABLE_DISTANCE:.0f}): nothing in the bank is "
               "genuinely comparable, so treat as inconclusive.")
        return DecisionReport(
            situation="foul", law=law["law"],
            probabilities={"foul": 50, "no_foul": 50},
            confidence="low", team_favored=None, n_similar=0,
            explanation=why,
            evidence={**event.features, **duel},
        )

    probs = {lbl: round(p * 100) for lbl, p in ret.probabilities.items()}
    probs.setdefault("foul", 0)
    probs.setdefault("no_foul", 0)
    # Confidence grows with neighbour agreement and the number of comparables.
    score = ret.agreement * min(ret.n_similar / float(k), 1.0)
    confidence = _confidence_from(score)
    # If a foul is the likelier call, the free kick goes to the fouled team.
    team_favored = event.victim_team if probs["foul"] >= probs["no_foul"] else None
    return DecisionReport(
        situation="foul",
        law=law["law"],
        probabilities=probs,
        confidence=confidence,
        team_favored=team_favored,
        n_similar=ret.n_similar,
        explanation=(law["criterion"]
                     + f"  Nearest cases: {ret.neighbours}; agreement={ret.agreement:.2f}."),
        evidence={**event.features, **duel},
    )
