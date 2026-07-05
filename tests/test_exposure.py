from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from saferoads.exposure import (
    W_P2W_VULNERABILITY,
    W_PEDESTRIAN_PRESENCE,
    apply_nda_exposure,
    nda_exposure_index,
    p2w_vulnerability_index,
    pedestrian_presence_index,
)


def test_weights_sum_to_one() -> None:
    assert W_PEDESTRIAN_PRESENCE + W_P2W_VULNERABILITY == 1.0


def test_pedestrian_presence_binary_and_fraction() -> None:
    binary = pedestrian_presence_index(pd.Series([True, False, True]))
    assert list(binary) == [1.0, 0.0, 1.0]
    # continuous UrbanPC: clipped to [0,1], NaN -> 0
    frac = pedestrian_presence_index(
        pd.Series([False, False, False]),
        urban_fraction=pd.Series([0.3, 1.5, np.nan]),
    )
    assert list(frac) == [0.3, 1.0, 0.0]


def test_p2w_vulnerability_from_helmet() -> None:
    out = p2w_vulnerability_index(pd.Series([60.0, 100.0, 0.0, np.nan]))
    assert out.tolist() == pytest.approx([0.4, 0.0, 1.0, 0.0])


def test_nda_exposure_index_weighting() -> None:
    exp = nda_exposure_index(pd.Series([1.0, 0.0]), pd.Series([0.4, 0.4]))
    # 0.5*1 + 0.5*0.4 = 0.7 ; 0.5*0 + 0.5*0.4 = 0.2
    assert exp.tolist() == pytest.approx([0.7, 0.2])


def _scored_frame() -> pd.DataFrame:
    # minimal scored frame: misalignment and speeding fixed, exposure to be set
    return pd.DataFrame(
        {
            "segment_id": ["a", "b"],
            "limit_excess_kmh": [30.0, -5.0],
            "score_misalignment": [30.0, 0.0],
            "score_exposure": [0.0, 0.0],
            "score_speeding": [8.0, 0.0],
            "speed_safety_score": [38.0, 0.0],
            "risk_flag": [False, False],
            "vru_exposure": [0.0, 0.0],
        }
    )


def test_apply_nda_exposure_recombines_and_flags() -> None:
    scored = _scored_frame()
    before = scored.copy()
    out = apply_nda_exposure(scored, pd.Series([0.7, 0.2]))
    # score_exposure = 100 * 0.3 * exposure
    assert out["score_exposure"].tolist() == pytest.approx([21.0, 6.0])
    # total = misalignment + exposure + speeding
    assert out["speed_safety_score"].tolist() == pytest.approx([59.0, 6.0])
    # row a: excess>0 and exposure 0.7>=0.25 -> flag; row b: excess<0 -> no flag
    assert out["risk_flag"].tolist() == [True, False]
    # breakdown still sums exactly to the total
    parts = out["score_misalignment"] + out["score_exposure"] + out["score_speeding"]
    assert np.allclose(parts, out["speed_safety_score"])
    # input not mutated
    pd.testing.assert_frame_equal(scored, before)


def test_apply_nda_exposure_flag_needs_both_conditions() -> None:
    scored = _scored_frame()
    # high exposure but negative excess (row b) must NOT flag
    out = apply_nda_exposure(scored, pd.Series([0.1, 0.9]))
    assert out["risk_flag"].tolist() == [False, False]
