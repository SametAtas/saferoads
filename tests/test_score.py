from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from saferoads.score import (
    SCORE_WEIGHT_EXPOSURE,
    SCORE_WEIGHT_MISALIGNMENT,
    SCORE_WEIGHT_SPEEDING,
    misalignment_component,
    score_segments,
    speeding_component,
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


# --- Archetype scores ---

def test_arch_school_zone_scores() -> None:
    # excess=30 -> mis=0.6; vru=0.50; gap=-1 -> spd=0
    df = make_synthetic_segments(n=3, seed=0)
    result = score_segments(df)
    row = result[result["segment_id"] == "arch_school_zone"].iloc[0]
    assert row["score_misalignment"] == pytest.approx(30.0, abs=1e-9)
    assert row["score_exposure"] == pytest.approx(15.0, abs=1e-9)
    assert row["score_speeding"] == pytest.approx(0.0, abs=1e-9)
    assert row["speed_safety_score"] == pytest.approx(45.0, abs=1e-9)


def test_arch_speed_discrepancy_scores() -> None:
    # excess=50 -> mis saturated=1.0; vru=0.636; gap=-50 -> spd=0
    df = make_synthetic_segments(n=3, seed=0)
    result = score_segments(df)
    row = result[result["segment_id"] == "arch_speed_discrepancy"].iloc[0]
    assert row["score_misalignment"] == pytest.approx(50.0, abs=1e-9)
    assert row["score_exposure"] == pytest.approx(19.08, abs=1e-9)
    assert row["score_speeding"] == pytest.approx(0.0, abs=1e-9)
    assert row["speed_safety_score"] == pytest.approx(69.08, abs=1e-9)


def test_arch_rural_p2w_scores() -> None:
    # excess=20 -> mis=0.4; vru=0.2952; gap=-2 -> spd=0
    df = make_synthetic_segments(n=3, seed=0)
    result = score_segments(df)
    row = result[result["segment_id"] == "arch_rural_p2w"].iloc[0]
    assert row["score_misalignment"] == pytest.approx(20.0, abs=1e-9)
    assert row["score_exposure"] == pytest.approx(8.856, abs=1e-9)
    assert row["score_speeding"] == pytest.approx(0.0, abs=1e-9)
    assert row["speed_safety_score"] == pytest.approx(28.856, abs=1e-9)


def test_archetype_ranking_discrepancy_gt_school_gt_rural() -> None:
    df = make_synthetic_segments(n=3, seed=0)
    result = score_segments(df)
    scores = result.set_index("segment_id")["speed_safety_score"]
    assert scores["arch_speed_discrepancy"] > scores["arch_school_zone"]
    assert scores["arch_school_zone"] > scores["arch_rural_p2w"]


# --- Speeding path ---

def test_speeding_path_scores() -> None:
    # mixed_urban; excess=0 -> mis=0; gap=+15 -> spd=0.75; vru=0.20
    df = _make_row(
        posted_limit_kmh=50.0,
        mean_speed_kmh=55.0,
        p85_speed_kmh=65.0,
        is_urban=True,
        school_proximity_m=500.0,
        market_proximity_m=500.0,
        population_density_per_km2=2000.0,
        p2w_share=0.10,
        intersection_density_per_km=2.0,
    )
    result = score_segments(df)
    row = result.iloc[0]
    assert row["score_misalignment"] == pytest.approx(0.0, abs=1e-9)
    assert row["score_speeding"] == pytest.approx(15.0, abs=1e-9)
    assert row["score_exposure"] == pytest.approx(6.0, abs=1e-9)
    assert row["speed_safety_score"] == pytest.approx(21.0, abs=1e-9)


# --- Saturation ---

def test_saturation_misalignment_component() -> None:
    df = pd.DataFrame({"limit_excess_kmh": [60.0]})
    assert misalignment_component(df).iloc[0] == pytest.approx(1.0, abs=1e-9)


def test_saturation_speeding_component() -> None:
    df = pd.DataFrame({"operating_gap_kmh": [25.0]})
    assert speeding_component(df).iloc[0] == pytest.approx(1.0, abs=1e-9)


# --- Weight sum ---

def test_score_weights_sum_to_one() -> None:
    assert (
        SCORE_WEIGHT_MISALIGNMENT + SCORE_WEIGHT_EXPOSURE + SCORE_WEIGHT_SPEEDING
        == pytest.approx(1.0)
    )


# --- Breakdown property and range ---

def test_breakdown_sums_to_total_and_score_in_range() -> None:
    df = make_synthetic_segments(n=50, seed=0)
    result = score_segments(df)
    col_sum = (
        result["score_misalignment"]
        + result["score_exposure"]
        + result["score_speeding"]
    )
    assert np.allclose(col_sum, result["speed_safety_score"])
    assert (result["speed_safety_score"] >= 0).all()
    assert (result["speed_safety_score"] <= 100).all()


# --- score_segments contract ---

def test_score_segments_does_not_mutate_input() -> None:
    df = make_synthetic_segments(n=5, seed=0)
    before = df.copy()
    score_segments(df)
    pd.testing.assert_frame_equal(df, before)


def test_score_segments_raises_on_invalid_segments() -> None:
    df = make_synthetic_segments(n=5, seed=0).drop(columns=["p2w_share"])
    with pytest.raises(ValueError):
        score_segments(df)


def test_score_segments_is_deterministic() -> None:
    df = make_synthetic_segments(n=5, seed=0)
    pd.testing.assert_frame_equal(score_segments(df), score_segments(df))


def test_score_segments_final_column_order() -> None:
    df = make_synthetic_segments(n=5, seed=0)
    result = score_segments(df)
    expected_tail = [
        "vru_exposure",
        "risk_flag",
        "score_misalignment",
        "score_exposure",
        "score_speeding",
        "speed_safety_score",
    ]
    assert list(result.columns[-6:]) == expected_tail
