"""Offside evaluation (Law 11) on positional data.

This mirrors how semi-automated offside technology reasons: at the instant the
ball is played by a team-mate, find the line of the second-to-last defender and
check whether the receiving attacker is beyond it (and beyond the ball, in the
opponent half). We additionally report the *margin* in centimetres, because the
margin is exactly what makes a call "clear" or "subjective".
"""

from __future__ import annotations

from dataclasses import dataclass

from .core import FrameState, MatchContext, Player


@dataclass
class OffsideResult:
    attacking_team: str
    receiver_pid: int | None
    in_offside_position: bool
    margin_cm: float            # +ve => beyond the 2nd-last defender (offside side)
    second_last_defender_pid: int | None
    explanation: str
    clarity: float              # 0 (line call) .. 1 (clear), from |margin|


def _along(sign: int, p) -> float:
    """Progress of a position toward the attacking goal (bigger = more forward)."""
    return sign * p.x


def evaluate_offside(
    frame: FrameState,
    ctx: MatchContext,
    attacking_team: str,
    receiver_pid: int | None = None,
) -> OffsideResult:
    sign = ctx.attacking_sign(attacking_team)
    defenders = [p for p in frame.players if p.team != attacking_team]
    attackers = [p for p in frame.players if p.team == attacking_team]

    # Defender line: sort by forwardness; last defender is usually the keeper,
    # the second-last defender defines the offside line.
    defenders_sorted = sorted(defenders, key=lambda d: _along(sign, d.pos), reverse=True)
    if len(defenders_sorted) >= 2:
        second_last = defenders_sorted[1]
    elif defenders_sorted:
        second_last = defenders_sorted[0]
    else:
        return OffsideResult(attacking_team, receiver_pid, False, 0.0, None,
                             "No defenders present.", 1.0)

    line = _along(sign, second_last.pos)
    ball_fwd = _along(sign, frame.ball.pos)

    # Pick the attacker being judged: the named receiver, else the most-forward
    # attacker (the one most likely to be flagged).
    if receiver_pid is not None:
        receiver = frame.player(receiver_pid)
    else:
        receiver = max(attackers, key=lambda a: _along(sign, a.pos), default=None)
    if receiver is None:
        return OffsideResult(attacking_team, None, False, 0.0, second_last.pid,
                             "No attacker to evaluate.", 1.0)

    rec_fwd = _along(sign, receiver.pos)
    in_opp_half = rec_fwd > 0.0
    ahead_of_ball = rec_fwd > ball_fwd
    margin_m = rec_fwd - line                       # +ve => past the defender line
    beyond_defender = margin_m > 0.0

    in_position = in_opp_half and ahead_of_ball and beyond_defender
    margin_cm = margin_m * 100.0
    clarity = min(abs(margin_cm) / 50.0, 1.0)       # 50 cm or more => unambiguous

    if not in_opp_half:
        reason = "Onside: receiver is in their own half (Law 11 does not apply)."
    elif not ahead_of_ball:
        reason = "Onside: receiver is level with or behind the ball."
    elif in_position:
        reason = (f"Offside position: receiver is {margin_cm:+.0f} cm beyond the "
                  f"second-last defender (#{second_last.pid}) when the ball was played.")
    else:
        reason = (f"Onside: receiver is {abs(margin_cm):.0f} cm behind/level with the "
                  f"second-last defender (#{second_last.pid}).")

    return OffsideResult(
        attacking_team=attacking_team,
        receiver_pid=receiver.pid,
        in_offside_position=in_position,
        margin_cm=margin_cm,
        second_last_defender_pid=second_last.pid,
        explanation=reason,
        clarity=clarity,
    )
