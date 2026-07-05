from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from saferoads.schema import (
    REQUIRED_COLUMNS,
    _check_categoricals,
    _check_columns,
    _check_numeric_bounds,
    validate_segments,
)


def _valid_df(n: int = 3) -> pd.DataFrame:
    """Build a minimal valid DataFrame with n rows for use in schema tests."""
    return pd.DataFrame(
        {
            "segment_id": [f"seg_{i}" for i in range(n)],
            "posted_limit_kmh": np.full(n, 50.0),
            "mean_speed_kmh": np.full(n, 40.0),
            "p85_speed_kmh": np.full(n, 48.0),
            "traffic_intensity": np.full(n, 300.0),
            "functional_class": ["collector"] * n,
            "is_urban": [True] * n,
            "intersection_density_per_km": np.full(n, 2.0),
            "length_m": np.full(n, 500.0),
            "school_proximity_m": np.full(n, 200.0),
            "market_proximity_m": np.full(n, 300.0),
            "population_density_per_km2": np.full(n, 2000.0),
            "p2w_share": np.full(n, 0.10),
        }
    )


def test_required_columns_has_all_expected_keys() -> None:
    expected = {
        "segment_id",
        "posted_limit_kmh",
        "mean_speed_kmh",
        "p85_speed_kmh",
        "traffic_intensity",
        "functional_class",
        "is_urban",
        "intersection_density_per_km",
        "length_m",
        "school_proximity_m",
        "market_proximity_m",
        "population_density_per_km2",
        "p2w_share",
    }
    assert set(REQUIRED_COLUMNS.keys()) == expected


def test_required_columns_dtype_kinds() -> None:
    float_cols = {
        "posted_limit_kmh",
        "mean_speed_kmh",
        "p85_speed_kmh",
        "traffic_intensity",
        "intersection_density_per_km",
        "length_m",
        "school_proximity_m",
        "market_proximity_m",
        "population_density_per_km2",
        "p2w_share",
    }
    for col in float_cols:
        assert REQUIRED_COLUMNS[col] == "f", f"{col} should map to 'f'"
    assert REQUIRED_COLUMNS["segment_id"] == "O"
    assert REQUIRED_COLUMNS["functional_class"] == "O"
    assert REQUIRED_COLUMNS["is_urban"] == "b"


def test_validate_segments_valid_df_returns_no_problems() -> None:
    assert validate_segments(_valid_df()) == []


def test_check_columns_missing_column() -> None:
    df = _valid_df().drop(columns=["p2w_share"])
    problems = _check_columns(df)
    assert any("p2w_share" in p for p in problems)


def test_check_columns_wrong_dtype() -> None:
    df = _valid_df()
    df["posted_limit_kmh"] = df["posted_limit_kmh"].astype(str)
    problems = _check_columns(df)
    assert any("posted_limit_kmh" in p for p in problems)


def test_validate_segments_missing_column() -> None:
    df = _valid_df().drop(columns=["mean_speed_kmh"])
    problems = validate_segments(df)
    assert any("mean_speed_kmh" in p for p in problems)


def test_check_numeric_bounds_negative_speed() -> None:
    df = _valid_df()
    df.loc[0, "mean_speed_kmh"] = -5.0
    problems = _check_numeric_bounds(df)
    assert any("mean_speed_kmh" in p for p in problems)


def test_check_numeric_bounds_negative_posted_limit() -> None:
    df = _valid_df()
    df.loc[0, "posted_limit_kmh"] = -10.0
    problems = _check_numeric_bounds(df)
    assert any("posted_limit_kmh" in p for p in problems)


def test_check_numeric_bounds_negative_length() -> None:
    df = _valid_df()
    df.loc[0, "length_m"] = -100.0
    problems = _check_numeric_bounds(df)
    assert any("length_m" in p for p in problems)


def test_check_numeric_bounds_p85_less_than_mean() -> None:
    df = _valid_df()
    df.loc[0, "p85_speed_kmh"] = 30.0  # less than mean_speed_kmh of 40.0
    problems = _check_numeric_bounds(df)
    assert any("p85" in p for p in problems)


def test_check_numeric_bounds_p2w_share_above_one() -> None:
    df = _valid_df()
    df.loc[0, "p2w_share"] = 1.5
    problems = _check_numeric_bounds(df)
    assert any("p2w_share" in p for p in problems)


def test_check_numeric_bounds_p2w_share_below_zero() -> None:
    df = _valid_df()
    df.loc[0, "p2w_share"] = -0.1
    problems = _check_numeric_bounds(df)
    assert any("p2w_share" in p for p in problems)


def test_check_categoricals_unknown_functional_class() -> None:
    df = _valid_df()
    df.loc[0, "functional_class"] = "highway"
    problems = _check_categoricals(df)
    assert any("functional_class" in p for p in problems)


def test_check_categoricals_all_valid_classes() -> None:
    for fc in ("motorway", "arterial", "collector", "local"):
        df = _valid_df()
        df["functional_class"] = fc
        assert _check_categoricals(df) == [], f"{fc} should be accepted"
