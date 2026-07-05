from __future__ import annotations

import pandas as pd

from saferoads.risk import identify_risks

# Posted-limit excess at which the misalignment component saturates at 1.0.
# A segment whose posted limit is 50 km/h above its Safe System reference is
# treated as maximally misaligned; further excess yields no additional penalty.
# Provisional; recalibrated in Task 6.
EXCESS_CAP_KMH: float = 50.0

# Positive operating gap (p85 above posted limit) at which the speeding
# component saturates. A gap of 20 km/h implies the limit has no behavioural
# authority; further over-speeding adds no marginal score.
# Provisional; recalibrated in Task 6.
GAP_CAP_KMH: float = 20.0

# Component weights; must sum to 1.0 so speed_safety_score stays in [0, 100].
# Rationale: limit-vs-context misalignment is the core signal; exposure scales
# its consequence; observed speeding signals enforcement failure on top.
# Precedent: severity-weighted points ranking, ADB p. 4.5-3.
SCORE_WEIGHT_MISALIGNMENT: float = 0.5
SCORE_WEIGHT_EXPOSURE: float = 0.3
SCORE_WEIGHT_SPEEDING: float = 0.2


def misalignment_component(assessed: pd.DataFrame) -> pd.Series:
    """Return a [0, 1] misalignment signal from limit_excess_kmh.

    Negative excess (posted limit at or below the Safe System reference)
    scores 0 rather than subtracting - a compliant limit is no penalty.
    NaN contributes 0.0.
    """
    return (
        assessed["limit_excess_kmh"]
        .div(EXCESS_CAP_KMH)
        .clip(0.0, 1.0)
        .fillna(0.0)
    )


def speeding_component(assessed: pd.DataFrame) -> pd.Series:
    """Return a [0, 1] speeding signal from operating_gap_kmh.

    Negative gaps (p85 below posted limit, i.e. flow suppressed by the
    environment) score 0 - that signal is already captured by misalignment.
    NaN contributes 0.0.
    """
    return (
        assessed["operating_gap_kmh"]
        .div(GAP_CAP_KMH)
        .clip(0.0, 1.0)
        .fillna(0.0)
    )


def score_segments(segments: pd.DataFrame) -> pd.DataFrame:
    """Validate segments and return a new frame with the Speed Safety Score breakdown.

    Calls identify_risks (validation included; raises ValueError on schema
    problems). Appends four columns in order: score_misalignment, score_exposure,
    score_speeding, speed_safety_score. The three breakdown columns sum exactly
    to speed_safety_score, making the score auditable for non-technical officials.
    speed_safety_score is in [0, 100]; higher means higher intervention priority.

    Input DataFrame is never mutated.
    """
    result = identify_risks(segments)
    result["score_misalignment"] = (
        100.0 * SCORE_WEIGHT_MISALIGNMENT * misalignment_component(result)
    )
    result["score_exposure"] = 100.0 * SCORE_WEIGHT_EXPOSURE * result["vru_exposure"]
    result["score_speeding"] = (
        100.0 * SCORE_WEIGHT_SPEEDING * speeding_component(result)
    )
    result["speed_safety_score"] = (
        result["score_misalignment"]
        + result["score_exposure"]
        + result["score_speeding"]
    )
    return result
