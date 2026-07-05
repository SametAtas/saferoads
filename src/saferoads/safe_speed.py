from __future__ import annotations

import numpy as np
import pandas as pd

from saferoads.safe_system import (
    CONTEXT_REFERENCE_KMH,
    MARKET_ZONE_M,
    PEDESTRIAN_ACTIVITY_DENSITY_PER_KM2,
    SCHOOL_ZONE_M,
)
from saferoads.schema import validate_segments

# All valid context labels, ordered from most to least protective.
CONTEXTS: tuple[str, ...] = (
    "pedestrian_priority",
    "mixed_urban",
    "rural_undivided",
    "motorway",
)


def infer_context(segments: pd.DataFrame) -> pd.Series:
    """Return the street context for each segment; values are drawn from CONTEXTS.

    Precedence (first match wins):
    1. functional_class == "motorway" -> "motorway"  (separation trumps proximity)
    2. school_proximity_m <= SCHOOL_ZONE_M, or market_proximity_m <= MARKET_ZONE_M,
       or (is_urban and population_density_per_km2 >= PEDESTRIAN_ACTIVITY_DENSITY_PER_KM2)
       -> "pedestrian_priority"
    3. is_urban -> "mixed_urban"
    4. otherwise -> "rural_undivided"

    NaN in any contextual column is treated as the condition not being met,
    degrading gracefully to the less protective context. This is a documented
    scalability property for data-poor settings, after ADB p. 4.5-4.
    """
    is_motorway = segments["functional_class"] == "motorway"
    near_school = segments["school_proximity_m"] <= SCHOOL_ZONE_M
    near_market = segments["market_proximity_m"] <= MARKET_ZONE_M
    dense_urban = segments["is_urban"] & (
        segments["population_density_per_km2"] >= PEDESTRIAN_ACTIVITY_DENSITY_PER_KM2
    )
    is_ped_priority = near_school | near_market | dense_urban
    labels = np.select(
        [is_motorway, is_ped_priority, segments["is_urban"]],
        ["motorway", "pedestrian_priority", "mixed_urban"],
        default="rural_undivided",
    )
    return pd.Series(labels, index=segments.index, dtype=object)


def reference_speeds(contexts: pd.Series) -> pd.Series:
    """Map each context label to its Safe System reference speed in km/h.

    Raises ValueError naming any value not in CONTEXTS; callers should obtain
    labels from infer_context to guarantee validity before calling this function.
    """
    unknown = set(contexts.unique()) - set(CONTEXTS)
    if unknown:
        raise ValueError(f"unknown context values: {sorted(unknown)}")
    return contexts.map(CONTEXT_REFERENCE_KMH).astype(float)


def assess_safe_speed(segments: pd.DataFrame) -> pd.DataFrame:
    """Validate segments and return a new frame with four assessment columns appended.

    Added columns in order: street_context (str), safe_speed_kmh (float),
    limit_excess_kmh = posted_limit_kmh - safe_speed_kmh (positive = limit exceeds
    Safe System reference, the core misalignment signal), operating_gap_kmh =
    p85_speed_kmh - posted_limit_kmh (positive = non-credible limit; strongly
    negative = environment suppresses flow below what the limit allows).

    Raises ValueError listing all schema problems if validate_segments finds any.
    The input DataFrame is never mutated.
    """
    problems = validate_segments(segments)
    if problems:
        raise ValueError("segment validation failed:\n" + "\n".join(problems))
    result = segments.copy()
    result["street_context"] = infer_context(segments)
    result["safe_speed_kmh"] = reference_speeds(result["street_context"])
    result["limit_excess_kmh"] = result["posted_limit_kmh"] - result["safe_speed_kmh"]
    result["operating_gap_kmh"] = result["p85_speed_kmh"] - result["posted_limit_kmh"]
    return result
