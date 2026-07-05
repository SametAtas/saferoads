from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from saferoads.safe_speed import CONTEXTS, assess_safe_speed, infer_context, reference_speeds
from saferoads.safe_system import (
    CONTEXT_REFERENCE_KMH,
    PEDESTRIAN_ACTIVITY_DENSITY_PER_KM2,
)
from saferoads.synthetic import make_synthetic_segments


def _make_row(**kwargs: object) -> pd.DataFrame:
    """Build a single-row valid DataFrame; keyword args override defaults.

    Provides sensible defaults for all required columns so individual tests
    only need to specify the fields relevant to what they are exercising.
    """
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


# --- Archetype context and derived-column tests ---

def test_arch_school_zone_is_pedestrian_priority_limit_excess_30() -> None:
    df = make_synthetic_segments(n=3, seed=0)
    result = assess_safe_speed(df)
    row = result[result["segment_id"] == "arch_school_zone"].iloc[0]
    assert row["street_context"] == "pedestrian_priority"
    assert row["limit_excess_kmh"] == 30.0


def test_arch_speed_discrepancy_is_pedestrian_priority_excess_50_gap_minus50() -> None:
    # Market at 80 m triggers pedestrian_priority (MARKET_ZONE_M = 150).
    df = make_synthetic_segments(n=3, seed=0)
    result = assess_safe_speed(df)
    row = result[result["segment_id"] == "arch_speed_discrepancy"].iloc[0]
    assert row["street_context"] == "pedestrian_priority"
    assert row["limit_excess_kmh"] == 50.0
    assert row["operating_gap_kmh"] == -50.0


def test_arch_rural_p2w_is_rural_undivided_limit_excess_20() -> None:
    df = make_synthetic_segments(n=3, seed=0)
    result = assess_safe_speed(df)
    row = result[result["segment_id"] == "arch_rural_p2w"].iloc[0]
    assert row["street_context"] == "rural_undivided"
    assert row["limit_excess_kmh"] == 20.0


# --- Precedence test ---

def test_motorway_beats_school_proximity() -> None:
    # functional_class == "motorway" must win even when school is 50 m away.
    df = _make_row(functional_class="motorway", school_proximity_m=50.0)
    ctx = infer_context(df)
    assert ctx.iloc[0] == "motorway"


# --- Each remaining context explicitly reachable ---

def test_mixed_urban_context() -> None:
    df = _make_row(
        is_urban=True,
        school_proximity_m=500.0,
        market_proximity_m=500.0,
        population_density_per_km2=2000.0,
    )
    ctx = infer_context(df)
    assert ctx.iloc[0] == "mixed_urban"


def test_rural_undivided_context() -> None:
    df = _make_row(
        is_urban=False,
        school_proximity_m=500.0,
        market_proximity_m=500.0,
    )
    ctx = infer_context(df)
    assert ctx.iloc[0] == "rural_undivided"


def test_pedestrian_priority_via_dense_urban() -> None:
    # Exercises the population_density path independent of proximity signals.
    density = float(PEDESTRIAN_ACTIVITY_DENSITY_PER_KM2) + 1.0
    df = _make_row(
        is_urban=True,
        school_proximity_m=500.0,
        market_proximity_m=500.0,
        population_density_per_km2=density,
    )
    ctx = infer_context(df)
    assert ctx.iloc[0] == "pedestrian_priority"


# --- NaN handling ---

def test_nan_proximity_urban_low_density_gives_mixed_urban_no_exception() -> None:
    # NaN must not satisfy the <= conditions; the segment falls through to mixed_urban.
    df = _make_row(
        is_urban=True,
        population_density_per_km2=2000.0,
        school_proximity_m=np.nan,
        market_proximity_m=np.nan,
    )
    ctx = infer_context(df)
    assert ctx.iloc[0] == "mixed_urban"


# --- reference_speeds ---

def test_reference_speeds_maps_all_contexts() -> None:
    speeds = reference_speeds(pd.Series(list(CONTEXTS)))
    expected = [float(CONTEXT_REFERENCE_KMH[c]) for c in CONTEXTS]
    assert list(speeds) == expected


def test_reference_speeds_raises_on_unknown_context() -> None:
    with pytest.raises(ValueError, match="unknown"):
        reference_speeds(pd.Series(["pedestrian_priority", "unknown_road_type"]))


# --- assess_safe_speed contract ---

def test_assess_safe_speed_row_count_preserved() -> None:
    df = make_synthetic_segments(n=10, seed=0)
    assert len(assess_safe_speed(df)) == len(df)


def test_assess_safe_speed_original_columns_preserved() -> None:
    df = make_synthetic_segments(n=5, seed=0)
    result = assess_safe_speed(df)
    assert set(df.columns).issubset(set(result.columns))
    assert len(result.columns) == len(df.columns) + 4


def test_assess_safe_speed_does_not_mutate_input() -> None:
    df = make_synthetic_segments(n=5, seed=0)
    before = df.copy()
    assess_safe_speed(df)
    pd.testing.assert_frame_equal(df, before)


def test_assess_safe_speed_is_deterministic() -> None:
    df = make_synthetic_segments(n=5, seed=0)
    pd.testing.assert_frame_equal(assess_safe_speed(df), assess_safe_speed(df))


def test_assess_safe_speed_raises_on_invalid_segments() -> None:
    df = make_synthetic_segments(n=5, seed=0).drop(columns=["p2w_share"])
    with pytest.raises(ValueError):
        assess_safe_speed(df)
