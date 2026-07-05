from __future__ import annotations

import pytest
import pandas as pd

from saferoads.schema import validate_segments
from saferoads.synthetic import _MIN_N, _random_row, make_synthetic_segments
import numpy as np


def test_output_passes_validate_segments() -> None:
    df = make_synthetic_segments(n=20, seed=0)
    assert validate_segments(df) == []


def test_determinism_same_seed_produces_identical_frames() -> None:
    df1 = make_synthetic_segments(n=20, seed=42)
    df2 = make_synthetic_segments(n=20, seed=42)
    pd.testing.assert_frame_equal(df1, df2)


def test_different_seeds_produce_different_frames() -> None:
    df1 = make_synthetic_segments(n=20, seed=0)
    df2 = make_synthetic_segments(n=20, seed=1)
    assert not df1.equals(df2)


def test_output_row_count_matches_n() -> None:
    for n in (3, 10, 50):
        assert len(make_synthetic_segments(n=n, seed=0)) == n


def test_n_below_minimum_raises_value_error() -> None:
    with pytest.raises(ValueError, match=str(_MIN_N)):
        make_synthetic_segments(n=_MIN_N - 1, seed=0)


def test_school_zone_archetype_present() -> None:
    df = make_synthetic_segments(n=5, seed=0)
    arch = df[df["segment_id"] == "arch_school_zone"]
    assert len(arch) == 1
    row = arch.iloc[0]
    assert row["school_proximity_m"] < 100.0   # near a school
    assert row["posted_limit_kmh"] >= 50.0     # over-posted


def test_speed_discrepancy_archetype_present() -> None:
    df = make_synthetic_segments(n=5, seed=0)
    arch = df[df["segment_id"] == "arch_speed_discrepancy"]
    assert len(arch) == 1
    row = arch.iloc[0]
    # Operating speed is far below the posted limit.
    assert row["posted_limit_kmh"] - row["mean_speed_kmh"] >= 30.0


def test_rural_p2w_archetype_present() -> None:
    df = make_synthetic_segments(n=5, seed=0)
    arch = df[df["segment_id"] == "arch_rural_p2w"]
    assert len(arch) == 1
    row = arch.iloc[0]
    assert not row["is_urban"]
    assert row["p2w_share"] >= 0.25


def test_random_row_produces_valid_data() -> None:
    rng = np.random.default_rng(7)
    row = _random_row(0, rng)
    df = pd.DataFrame([row])
    df["is_urban"] = df["is_urban"].astype(bool)
    assert validate_segments(df) == []


def test_archetype_rows_are_not_mutated_across_calls() -> None:
    df1 = make_synthetic_segments(n=3, seed=0)
    df2 = make_synthetic_segments(n=3, seed=99)
    # Archetypes are fixed; only random rows differ.
    pd.testing.assert_frame_equal(df1.iloc[:3], df2.iloc[:3])
