from __future__ import annotations

import numpy as np
import pandas as pd

from saferoads.safe_speed import assess_safe_speed
from saferoads.safe_system import MARKET_ZONE_M, SCHOOL_ZONE_M

# Population density at which the pedestrian-activity proxy saturates at 1.0.
# Provisional; NMVs and pedestrians can dominate city streets in the region
# (ADB guidelines p. 4.4-7); recalibrated in Task 6.
EXPOSURE_DENSITY_CAP_PER_KM2: int = 10000

# Nonmotorised/motorcycle flows can exceed 50 percent of traffic on city streets
# in the region (ADB guidelines p. 4.4-7); shares at or above this saturate
# the p2w subindex. Provisional; recalibrated in Task 6.
P2W_SHARE_CAP: float = 0.5

# Conflict-point density at which the intersection subindex saturates.
# Provisional; recalibrated in Task 6.
INTERSECTION_DENSITY_CAP_PER_KM: float = 10.0

# Subindex weights; must sum to 1.0 to keep vru_exposure in [0, 1].
# Pedestrians and riders dominate regional road fatalities: motorcyclists in
# more-motorised countries, pedestrians/NMVs in less-motorised ones
# (ADB p. 2-10..2-12). Intersection conflict density is a secondary signal.
W_PEDESTRIAN: float = 0.4
W_P2W: float = 0.4
W_CONFLICT: float = 0.2

# Minimum vru_exposure for a risk flag. Provisional by design: blackspot
# thresholds are jurisdiction-dependent and must be calibrated locally
# (ADB p. 4.5-3). Both excess speed AND meaningful exposure are required.
EXPOSURE_FLAG_THRESHOLD: float = 0.25


def pedestrian_activity_index(segments: pd.DataFrame) -> pd.Series:
    """Return a [0, 1] pedestrian-activity proxy for each segment.

    Proximity to a school or market is the primary signal (binary 1.0 when
    within the respective zone); population density provides a continuous
    fallback where proximity data are absent. The max of the two signals is
    taken so either alone is sufficient: a school zone in a low-density area
    and a dense corridor with no mapped facilities both register fully.

    NaN in any input column contributes 0.0 (graceful degradation, ADB p. 4.5-4).
    """
    near_school = segments["school_proximity_m"] <= SCHOOL_ZONE_M
    near_market = segments["market_proximity_m"] <= MARKET_ZONE_M
    proximity_signal = (near_school | near_market).astype(float)
    density_signal = (
        segments["population_density_per_km2"]
        .div(EXPOSURE_DENSITY_CAP_PER_KM2)
        .clip(0.0, 1.0)
        .fillna(0.0)
    )
    out = np.maximum(proximity_signal.to_numpy(), density_signal.to_numpy())
    return pd.Series(out, index=segments.index, dtype=float)


def p2w_exposure_index(segments: pd.DataFrame) -> pd.Series:
    """Return a [0, 1] powered-two-wheeler exposure subindex for each segment.

    Scaled by P2W_SHARE_CAP and clipped so shares above the cap do not
    inflate the composite index past 1.0. NaN contributes 0.0.
    """
    return (
        segments["p2w_share"]
        .div(P2W_SHARE_CAP)
        .clip(0.0, 1.0)
        .fillna(0.0)
    )


def conflict_index(segments: pd.DataFrame) -> pd.Series:
    """Return a [0, 1] at-grade conflict subindex for each segment.

    Intersection density per km proxies conflict-point exposure; scaled by
    INTERSECTION_DENSITY_CAP_PER_KM and clipped. NaN contributes 0.0.
    """
    return (
        segments["intersection_density_per_km"]
        .div(INTERSECTION_DENSITY_CAP_PER_KM)
        .clip(0.0, 1.0)
        .fillna(0.0)
    )


def vru_exposure_index(segments: pd.DataFrame) -> pd.Series:
    """Return the weighted VRU exposure index in [0, 1] for each segment.

    Weighted sum of the three subindices. Always in [0, 1] because subindices
    are clipped to [0, 1] and W_PEDESTRIAN + W_P2W + W_CONFLICT == 1.0.
    Interpretable: each subindex and its weight are independently auditable.
    """
    ped = pedestrian_activity_index(segments)
    p2w = p2w_exposure_index(segments)
    conf = conflict_index(segments)
    return W_PEDESTRIAN * ped + W_P2W * p2w + W_CONFLICT * conf


def identify_risks(segments: pd.DataFrame) -> pd.DataFrame:
    """Return a new frame combining safe-speed assessment with VRU exposure.

    Calls assess_safe_speed (which validates and raises ValueError on schema
    problems), then appends vru_exposure and risk_flag. Both conditions are
    required for a flag: excess speed on a low-exposure road is a lesser
    problem; adequate exposure under a survivable limit is acceptable.

    Column order appended to the original columns: street_context,
    safe_speed_kmh, limit_excess_kmh, operating_gap_kmh, vru_exposure,
    risk_flag. Input DataFrame is never mutated.
    """
    result = assess_safe_speed(segments)
    result["vru_exposure"] = vru_exposure_index(segments)
    result["risk_flag"] = (result["limit_excess_kmh"] > 0) & (
        result["vru_exposure"] >= EXPOSURE_FLAG_THRESHOLD
    )
    return result
