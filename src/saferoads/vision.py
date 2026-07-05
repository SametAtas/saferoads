from __future__ import annotations

from collections.abc import Mapping

import pandas as pd

from saferoads.risk import EXPOSURE_FLAG_THRESHOLD
from saferoads.safe_system import MOTORWAY_REFERENCE_KMH
from saferoads.score import SCORE_WEIGHT_MISALIGNMENT, misalignment_component

# Street-level imagery supplies the one thing the NDA speed data cannot: whether
# a road is structurally divided / grade-separated. A divided carriageway with a
# median removes the at-grade vulnerable-road-user conflict, so the Safe System
# survivable speed is the motorway reference, not the urban one. This is the
# arterial-vs-expressway correction: a vision review of the Thailand worklist
# found ~40% of top-ranked criticals were divided highways the speed-only model
# over-flagged (see outputs/vision_proof.md).

DIVIDED = "divided"
UNDIVIDED = "undivided"
UNKNOWN = "unknown"

# A divided/grade-separated road inherits the motorway Safe System reference.
DIVIDED_REFERENCE_KMH: int = MOTORWAY_REFERENCE_KMH  # 100 km/h


def apply_vision_context(
    scored: pd.DataFrame,
    road_structure: Mapping[str, str],
) -> pd.DataFrame:
    """Correct a scored frame with vision-detected road structure.

    road_structure maps segment_id -> {"divided", "undivided", "unknown"}.
    For 'divided' segments the safe-speed reference is lifted to the motorway
    reference (structural separation), which typically drops limit_excess to
    <= 0 and unflags the segment. 'undivided'/'unknown'/unmapped rows are left
    unchanged. Recomputes safe_speed_kmh, limit_excess_kmh, score_misalignment,
    speed_safety_score and risk_flag; the exposure and speeding pillars are
    untouched, so the three score parts still sum to the total. Input frame is
    not mutated; a `road_structure` column is appended.
    """
    out = scored.copy()
    struct = out["segment_id"].map(road_structure).fillna(UNKNOWN)
    divided = (struct == DIVIDED).to_numpy()

    out.loc[divided, "safe_speed_kmh"] = float(DIVIDED_REFERENCE_KMH)
    out["limit_excess_kmh"] = out["posted_limit_kmh"] - out["safe_speed_kmh"]
    out["score_misalignment"] = 100.0 * SCORE_WEIGHT_MISALIGNMENT * misalignment_component(out)
    out["speed_safety_score"] = (
        out["score_misalignment"] + out["score_exposure"] + out["score_speeding"]
    ).clip(0.0, 100.0)
    out["risk_flag"] = (out["limit_excess_kmh"] > 0) & (out["vru_exposure"] >= EXPOSURE_FLAG_THRESHOLD)
    out["road_structure"] = struct.to_numpy()
    return out
