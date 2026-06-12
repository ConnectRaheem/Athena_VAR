"""Machine-readable summary of the Laws of the Game relevant to ATHENA.

Source: IFAB Laws of the Game (see docs/RULES.md for the human-readable version
and citations). This module exists so the decision layer can attach the precise
Law and a plain-language criterion to every recommendation -- decisions should
be explainable, not just probabilities.

NOTE: this is a distilled summary for a proof-of-concept, NOT legal/official
text. Verify against the current IFAB edition before any real deployment.
"""

from __future__ import annotations

LAWS = {
    "offside": {
        "law": "Law 11 - Offside",
        "criterion": (
            "A player in an offside position (in the opponents' half, nearer the "
            "goal line than both the ball and the second-last opponent) is "
            "penalised only when involved in active play at the moment a "
            "team-mate plays the ball."
        ),
        "deterministic": True,
        "key_inputs": ["player positions", "ball position", "moment ball was played"],
    },
    "throw_in": {
        "law": "Law 15 - The Throw-In",
        "criterion": (
            "Awarded when the whole ball crosses the touchline; given to the "
            "opponents of the player who last touched it."
        ),
        "deterministic": True,
        "key_inputs": ["ball crosses touchline", "last touch"],
    },
    "corner": {
        "law": "Law 17 - The Corner Kick",
        "criterion": (
            "Awarded when the whole ball crosses the goal line (no goal) having "
            "last touched a defender; given to the attacking team."
        ),
        "deterministic": True,
        "key_inputs": ["ball crosses goal line", "last touch by defender"],
    },
    "goal_kick": {
        "law": "Law 16 - The Goal Kick",
        "criterion": (
            "Awarded when the whole ball crosses the goal line (no goal) having "
            "last touched an attacker; given to the defending team."
        ),
        "deterministic": True,
        "key_inputs": ["ball crosses goal line", "last touch by attacker"],
    },
    "foul": {
        "law": "Law 12 - Fouls and Misconduct",
        "criterion": (
            "A direct free kick is awarded for a careless, reckless or "
            "excessive-force challenge (kicking, tripping, charging, pushing, "
            "holding, etc.). Largely subjective -> ATHENA reports a probability "
            "from comparable historical decisions, never a verdict."
        ),
        "deterministic": False,
        "key_inputs": ["contact point", "speed/force", "body part", "ball proximity"],
    },
    "handball": {
        "law": "Law 12 - Handling the Ball",
        "criterion": (
            "An offence if a player deliberately touches the ball with hand/arm, "
            "or makes their body unnaturally bigger. Position of the arm relative "
            "to the body and to the ball is decisive -> probabilistic."
        ),
        "deterministic": False,
        "key_inputs": ["arm position vs body", "ball-to-arm distance", "deliberate?"],
    },
}


def law_for(situation_type: str) -> dict:
    return LAWS.get(situation_type, {
        "law": "Unknown",
        "criterion": "No rule mapping for this situation type.",
        "deterministic": False,
        "key_inputs": [],
    })
