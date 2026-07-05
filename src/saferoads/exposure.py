from __future__ import annotations

import pandas as pd

from saferoads.risk import EXPOSURE_FLAG_THRESHOLD
from saferoads.score import SCORE_WEIGHT_EXPOSURE

# NDA-only vulnerable-road-user exposure.
#
# The delivered NDA data has no per-segment school/market/population or P2W
# layer, so the original risk.py exposure index (which reads those schema
# columns) degrades to ~0. This module re-sources the exposure pillar from the
# signals the NDA data does carry, as decided in TASKS.md "Design decision
# (2026-06-16)": urban presence as a pedestrian/cyclist proxy, and helmet
# non-use as a powered-two-wheeler vulnerability term (the brief names P2W
# users explicitly). The misalignment and speeding pillars and the additive
# 0-100 composition are unchanged; only the exposure component is swapped.

# Subindex weights, provisional, must sum to 1.0. The conflict subindex from
# risk.py is dropped (no intersection-density source NDA-only); pedestrian
# presence and P2W vulnerability are renormalised to 0.5 / 0.5.
W_PEDESTRIAN_PRESENCE: float = 0.5
W_P2W_VULNERABILITY: float = 0.5


def pedestrian_presence_index(
    is_urban: pd.Series,
    urban_fraction: pd.Series | None = None,
) -> pd.Series:
    """Pedestrian/cyclist presence proxy in [0, 1].

    Uses the continuous urban fraction (Overture UrbanPC, available for
    Maharashtra) when supplied, else the binary urban/rural flag. NaN-safe:
    missing values contribute 0.0 (graceful degradation, as elsewhere).
    """
    if urban_fraction is not None:
        out = pd.to_numeric(urban_fraction, errors="coerce")
    else:
        out = pd.Series(is_urban).astype(float)
    return out.clip(lower=0.0, upper=1.0).fillna(0.0)


def p2w_vulnerability_index(helmet_use_pct: pd.Series) -> pd.Series:
    """Powered-two-wheeler vulnerability in [0, 1] from helmet non-use.

    helmet_use_pct is the share of riders wearing helmets (0-100); the
    unprotected share (100 - it) / 100 is the vulnerability. A coarse,
    boundary-level proxy that directly serves the brief's P2W focus. NaN-safe:
    missing helmet data contributes 0.0.
    """
    helmet = pd.to_numeric(helmet_use_pct, errors="coerce")
    return ((100.0 - helmet) / 100.0).clip(lower=0.0, upper=1.0).fillna(0.0)


def nda_exposure_index(
    pedestrian_presence: pd.Series,
    p2w_vulnerability: pd.Series,
) -> pd.Series:
    """Weighted NDA exposure index in [0, 1].

    Replaces risk.py's vru_exposure_index when running on NDA-only data.
    """
    ped = pd.Series(pedestrian_presence).astype(float)
    p2w = pd.Series(p2w_vulnerability).astype(float)
    return (W_PEDESTRIAN_PRESENCE * ped + W_P2W_VULNERABILITY * p2w).clip(0.0, 1.0)


def apply_nda_exposure(scored: pd.DataFrame, exposure: pd.Series) -> pd.DataFrame:
    """Swap the exposure pillar of a scored frame for the NDA exposure index.

    scored is the output of score.score_segments. Returns a NEW frame (input
    not mutated) with vru_exposure, score_exposure, speed_safety_score and
    risk_flag recomputed from `exposure`; score_misalignment and score_speeding
    are untouched, so the 0-100 breakdown still sums exactly to the total.
    risk_flag keeps the two-condition rule: over-posted limit AND meaningful
    exposure.
    """
    out = scored.copy()
    exp = pd.Series(exposure, index=out.index).astype(float).clip(0.0, 1.0)
    out["vru_exposure"] = exp
    out["score_exposure"] = 100.0 * SCORE_WEIGHT_EXPOSURE * exp
    out["speed_safety_score"] = (
        out["score_misalignment"] + out["score_exposure"] + out["score_speeding"]
    ).clip(0.0, 100.0)
    out["risk_flag"] = (out["limit_excess_kmh"] > 0) & (exp >= EXPOSURE_FLAG_THRESHOLD)
    return out
