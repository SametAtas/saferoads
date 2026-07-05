from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from saferoads.vision import (
    DIVIDED_REFERENCE_KMH,
    apply_vision_context,
)


def _scored() -> pd.DataFrame:
    # a: urban, posted 90 vs ref 50 -> excess 40, misalignment 40, total 70, flagged
    # b: urban, posted 80 vs ref 50 -> excess 30, misalignment 30, total 45, flagged
    # c: urban, posted 80 vs ref 50 -> like b, will be left unlabelled (unknown)
    return pd.DataFrame(
        {
            "segment_id": ["a", "b", "c"],
            "posted_limit_kmh": [90.0, 80.0, 80.0],
            "safe_speed_kmh": [50.0, 50.0, 50.0],
            "limit_excess_kmh": [40.0, 30.0, 30.0],
            "score_misalignment": [40.0, 30.0, 30.0],
            "score_exposure": [20.0, 15.0, 15.0],
            "score_speeding": [10.0, 0.0, 0.0],
            "speed_safety_score": [70.0, 45.0, 45.0],
            "vru_exposure": [0.7, 0.5, 0.5],
            "risk_flag": [True, True, True],
        }
    )


def test_divided_lifts_reference_and_unflags() -> None:
    scored = _scored()
    out = apply_vision_context(scored, {"a": "divided"}).set_index("segment_id")
    # a: ref -> 100, excess 90-100 = -10 -> misalignment 0
    assert out.loc["a", "safe_speed_kmh"] == float(DIVIDED_REFERENCE_KMH)
    assert out.loc["a", "limit_excess_kmh"] == -10.0
    assert out.loc["a", "score_misalignment"] == 0.0
    # exposure + speeding untouched -> total 0 + 20 + 10 = 30
    assert out.loc["a", "speed_safety_score"] == pytest.approx(30.0)
    assert bool(out.loc["a", "risk_flag"]) is False  # excess <= 0


def test_undivided_and_unknown_unchanged() -> None:
    scored = _scored()
    out = apply_vision_context(scored, {"a": "divided", "b": "undivided"}).set_index("segment_id")
    for sid in ("b", "c"):  # b explicitly undivided, c unmapped -> unknown
        assert out.loc[sid, "safe_speed_kmh"] == 50.0
        assert out.loc[sid, "score_misalignment"] == 30.0
        assert out.loc[sid, "speed_safety_score"] == pytest.approx(45.0)
        assert bool(out.loc[sid, "risk_flag"]) is True
    assert out.loc["c", "road_structure"] == "unknown"


def test_breakdown_still_sums_and_input_not_mutated() -> None:
    scored = _scored()
    before = scored.copy()
    out = apply_vision_context(scored, {"a": "divided", "b": "undivided", "c": "undivided"})
    parts = out["score_misalignment"] + out["score_exposure"] + out["score_speeding"]
    assert np.allclose(parts, out["speed_safety_score"])
    pd.testing.assert_frame_equal(scored, before)
