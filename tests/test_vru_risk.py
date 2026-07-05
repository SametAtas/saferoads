from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from saferoads.vru_risk import cyclist_risk, pedestrian_risk, twowheeler_risk, vru_band


def test_pedestrian_risk_anchors_to_adb_survival() -> None:
    out = pedestrian_risk(pd.Series([32.0, 48.0, 65.0, 40.0]))
    # ADB p.4.5-6 fatality (1 - survival): 5% at 32, 45% at 48, 85% at 65
    assert out.tolist() == pytest.approx([5.0, 45.0, 85.0, 25.0])


def test_twowheeler_risk_curve() -> None:
    out = twowheeler_risk(pd.Series([30.0, 50.0, 70.0]))
    assert out.tolist() == pytest.approx([5.0, 35.0, 75.0])


def test_pedestrian_more_vulnerable_than_rider_at_speed() -> None:
    f = pd.Series([50.0, 60.0])
    assert (pedestrian_risk(f) >= twowheeler_risk(f)).all()


def test_risk_clipped_and_nan_safe() -> None:
    out = pedestrian_risk(pd.Series([10.0, 200.0, np.nan]))
    assert out.iloc[0] >= 0 and out.iloc[1] <= 100
    assert np.isnan(out.iloc[2])


def test_vru_band_thresholds() -> None:
    bands = vru_band(pd.Series([25.0, 30.0, 59.9, 60.0, 90.0]))
    assert bands.tolist() == ["low", "moderate", "moderate", "high", "high"]


def test_cyclist_risk_curve() -> None:
    out = cyclist_risk(pd.Series([25.0, 40.0, 55.0, 70.0]))
    assert out.tolist() == pytest.approx([4.0, 30.0, 70.0, 88.0])
