from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from saferoads.vru_exposure import (
    EXPOSURE_FLOOR,
    apply_exposure,
    combined_exposure,
    population_exposure,
    vision_exposure,
)


def test_population_exposure_normalises_and_clips() -> None:
    out = population_exposure(pd.Series([15000.0, 7500.0, 30000.0, np.nan]))
    assert out.tolist() == pytest.approx([1.0, 0.5, 1.0, 0.0])


def test_vision_exposure_saturates_at_cap() -> None:
    assert vision_exposure(pd.Series([2.0, 1.0, 3.0]), 2.0).tolist() == pytest.approx([1.0, 0.5, 1.0])


def test_combined_exposure_takes_either_signal() -> None:
    # vision low but population high, and vice versa -> the higher presence wins
    out = combined_exposure(pd.Series([0.4, 0.9]), pd.Series([0.7, 0.1]))
    assert out.tolist() == pytest.approx([0.7, 0.9])


def test_apply_exposure_rule_b() -> None:
    # floor 0.6: exposure 1 -> full hazard, exposure 0 -> 0.6x, exposure 0.5 -> 0.8x
    out = apply_exposure(pd.Series([80.0, 80.0, 80.0]), pd.Series([1.0, 0.0, 0.5]))
    assert out.tolist() == pytest.approx([80.0, 48.0, 64.0])


def test_fast_road_never_under_warned() -> None:
    # a max-hazard road with zero exposure still warns at floor x hazard
    out = apply_exposure(pd.Series([100.0]), pd.Series([0.0]))
    assert out.iloc[0] == pytest.approx(100.0 * EXPOSURE_FLOOR)
