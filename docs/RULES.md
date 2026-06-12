# The Laws of the Game ATHENA reasons about

ATHENA attaches a precise Law and a plain-language criterion to every
recommendation — decisions should be explainable, not just probabilities. The
machine-readable summary lives in `athena/rules.py`; this is the human-readable
companion.

> **Caveat.** These are *distilled summaries for a proof-of-concept*, not official
> or legal text. The wording is paraphrased and simplified. Always verify against
> the current edition of the **IFAB Laws of the Game** (the official rule-maker for
> association football) before relying on any of it. Source: IFAB, *Laws of the
> Game*, theifab.com.

## Deterministic (decided by geometry)

### Law 11 — Offside
A player is in an *offside position* if, in the opponents' half, they are nearer to
the opponents' goal line than **both** the ball **and** the second-last opponent
(usually the last outfield defender, since the keeper is typically deepest). Being in
an offside position is not an offence in itself — it is penalised only when the player
becomes **involved in active play** at the moment a team-mate plays the ball.

ATHENA evaluates the position at the instant of the pass and reports the **margin in
centimetres** from the second-last defender's line. The margin drives confidence: a
large margin is a clear call, a few centimetres is a subjective line call. (ATHENA's
proof-of-concept judges *position*; it does not yet judge "active play" / interference.)

### Law 15 — The Throw-In
Awarded when **the whole of the ball** crosses the touchline, on the ground or in the
air. It is given to the **opponents** of the player who last touched it.

### Law 16 — The Goal Kick
Awarded when the whole of the ball crosses the goal line (no goal scored) having last
been touched by an **attacker**. It is given to the **defending** team.

### Law 17 — The Corner Kick
Awarded when the whole of the ball crosses the goal line (no goal scored) having last
been touched by a **defender**. It is given to the **attacking** team.

> Throw-in vs. goal kick vs. corner is fully determined by *which line the ball
> crossed* and *who touched it last* — so ATHENA decides these with geometry alone and
> high confidence, no historical comparison needed.

## Subjective (probability from comparable cases)

### Law 12 — Fouls and Misconduct
A direct free kick is awarded if a player commits a **careless, reckless, or
excessive-force** offence against an opponent — kicking, tripping, charging, jumping
at, striking, pushing, holding, or tackling. Whether a given challenge crosses that
line is a judgement call.

ATHENA does **not** return a verdict here. It locates the duel, extracts features
(closing speed, ball proximity, the players' separation), and retrieves the most
similar historical decisions to report a *probability* of "foul" vs. "no foul",
with a confidence that reflects how much the comparable cases agree.

### Law 12 — Handling the Ball
An offence if a player **deliberately** touches the ball with the hand/arm, or makes
their body **unnaturally bigger**. The position of the arm relative to the body and to
the ball is decisive. This is modelled the same way as fouls (probabilistic, feature
keys `arm_distance_from_body` / `ball_to_arm_dist_m` / `deliberate`), and cases exist
in the bank, but the event detector for handball is **not yet wired into the
pipeline** — see [ROADMAP.md](ROADMAP.md).
