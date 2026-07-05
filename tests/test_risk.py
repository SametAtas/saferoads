from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from saferoads.risk import (
    W_CONFLICT,
    W_P2W,
    W_PEDESTRIAN,
    conflict_index,
    identify_risks,
    p2w_exposure_index,
    pedestrian_activity_index,
    vru_exposure_index,
)
from saferoads.synthetic import make_synthetic_segments


def _make_row(**kwargs: object) -> pd.DataFrame:
    """Build a single-row valid DataFrame; keyword args override defaults."""
    row: dict[str, object] = {
        "segment_id": "test_seg",
        "posted_limit_kmh": 50.0,
        "mean_speed_kmh": 40.0,
        "p85_speed_kmh": 48.0,
        "traffic_intensity": 300.0,
        "functional_class": "collector",
        "is_urban": False,
        "intersection_density_per_km": 2.0,
        "length_m": 500.0,
        "school_proximity_m": 500.0,
        "market_proximity_m": 500.0,
        "population_density_per_km2": 2000.0,
        "p2w_share": 0.10,
    }
    row.update(kwargs)
    df = pd.DataFrame([row])
    df["is_urban"] = df["is_urban"].astype(bool)
    return df


# --- Archetype VRU exposure and risk flag ---

def test_arch_school_zone_vru_exposure_and_flag() -> None:
    # 0.4*1.0 + 0.4*(0.05/0.5) + 0.2*(3.0/10.0) = 0.50
    df = make_synthetic_segments(n=3, seed=0)
    result = identify_risks(df)
    row = result[result["segment_id"] == "arch_school_zone"].iloc[0]
    assert row["vru_exposure"] == pytest.approx(0.50, abs=1e-9)
    assert row["risk_flag"] is True or row["risk_flag"] == True


def test_arch_speed_discrepancy_vru_exposure_and_flag() -> None:
    # Market at 80 m -> proximity=1.0
    # 0.4*1.0 + 0.4*(0.12/0.5) + 0.2*(7.0/10.0) = 0.636
    df = make_synthetic_segments(n=3, seed=0)
    result = identify_risks(df)
    row = result[result["segment_id"] == "arch_speed_discrepancy"].iloc[0]
    assert row["vru_exposure"] == pytest.approx(0.636, abs=1e-9)
    assert row["risk_flag"] is True or row["risk_flag"] == True


def test_arch_rural_p2w_vru_exposure_and_flag() -> None:
    # 0.4*(180.0/10000.0) + 0.4*(0.35/0.5) + 0.2*(0.4/10.0) = 0.2952
    df = make_synthetic_segments(n=3, seed=0)
    result = identify_risks(df)
    row = result[result["segment_id"] == "arch_rural_p2w"].iloc[0]
    assert row["vru_exposure"] == pytest.approx(0.2952, abs=1e-9)
    assert row["risk_flag"] is True or row["risk_flag"] == True


# --- No-flag conditions ---

def test_no_flag_when_positive_excess_but_minimal_exposure() -> None:
    # Rural collector; excess = +10 but exposure = 0.064 < EXPOSURE_FLAG_THRESHOLD.
    # 0.4*(200/10000) + 0.4*(0.02/0.5) + 0.2*(2.0/10.0) = 0.008+0.016+0.04 = 0.064
    df = _make_row(
        posted_limit_kmh=80.0,
        mean_speed_kmh=70.0,
        p85_speed_kmh=75.0,
        functional_class="collector",
        is_urban=False,
        school_proximity_m=1000.0,
        market_proximity_m=1000.0,
        population_density_per_km2=200.0,
        p2w_share=0.02,
        intersection_density_per_km=2.0,
    )
    result = identify_risks(df)
    row = result.iloc[0]
    assert row["vru_exposure"] == pytest.approx(0.064, abs=1e-9)
    assert not row["risk_flag"]


def test_no_flag_when_limit_excess_not_positive() -> None:
    # School at 40 m -> pedestrian_priority -> safe_speed=30; posted=30 -> excess=0.
    df = _make_row(
        posted_limit_kmh=30.0,
        mean_speed_kmh=20.0,
        p85_speed_kmh=28.0,
        is_urban=True,
        school_proximity_m=40.0,
        market_proximity_m=500.0,
        population_density_per_km2=6000.0,
        p2w_share=0.3,
        intersection_density_per_km=5.0,
    )
    result = identify_risks(df)
    assert not result.iloc[0]["risk_flag"]


# --- NaN safety ---

def test_nan_columns_contribute_zero_no_exception() -> None:
    df = _make_row(
        p2w_share=np.nan,
        intersection_density_per_km=np.nan,
        population_density_per_km2=np.nan,
        school_proximity_m=np.nan,
        market_proximity_m=np.nan,
    )
    assert float(pedestrian_activity_index(df).iloc[0]) == pytest.approx(0.0, abs=1e-9)
    assert float(p2w_exposure_index(df).iloc[0]) == pytest.approx(0.0, abs=1e-9)
    assert float(conflict_index(df).iloc[0]) == pytest.approx(0.0, abs=1e-9)


# --- Saturation ---

def test_p2w_share_above_cap_saturates_at_one() -> None:
    df = _make_row(p2w_share=0.6)  # 0.6 > P2W_SHARE_CAP = 0.5
    assert float(p2w_exposure_index(df).iloc[0]) == pytest.approx(1.0, abs=1e-9)


def test_density_above_cap_gives_density_signal_one() -> None:
    # school/market are far so only the density path is exercised.
    df = _make_row(
        population_density_per_km2=20000.0,
        school_proximity_m=500.0,
        market_proximity_m=500.0,
    )
    assert float(pedestrian_activity_index(df).iloc[0]) == pytest.approx(1.0, abs=1e-9)


# --- Weight sum ---

def test_weights_sum_to_one() -> None:
    assert W_PEDESTRIAN + W_P2W + W_CONFLICT == pytest.approx(1.0)


# --- Bounds ---

def test_vru_exposure_within_unit_interval_for_synthetic_data() -> None:
    df = make_synthetic_segments(n=50, seed=0)
    exposure = vru_exposure_index(df)
    assert (exposure >= 0).all()
    assert (exposure <= 1).all()


# --- identify_risks contract ---

def test_identify_risks_does_not_mutate_input() -> None:
    df = make_synthetic_segments(n=5, seed=0)
    before = df.copy()
    identify_risks(df)
    pd.testing.assert_frame_equal(df, before)


def test_identify_risks_raises_on_invalid_segments() -> None:
    df = make_synthetic_segments(n=5, seed=0).drop(columns=["p2w_share"])
    with pytest.raises(ValueError):
        identify_risks(df)


def test_identify_risks_is_deterministic() -> None:
    df = make_synthetic_segments(n=5, seed=0)
    pd.testing.assert_frame_equal(identify_risks(df), identify_risks(df))


def test_identify_risks_final_column_order() -> None:
    df = make_synthetic_segments(n=5, seed=0)
    result = identify_risks(df)
    expected_tail = [
        "street_context",
        "safe_speed_kmh",
        "limit_excess_kmh",
        "operating_gap_kmh",
        "vru_exposure",
        "risk_flag",
    ]
    assert list(result.columns[-6:]) == expected_tail
