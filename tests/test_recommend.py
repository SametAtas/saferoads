from __future__ import annotations

import pandas as pd

from saferoads.recommend import recommend_limits


def _scored() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "segment_id": ["urban_over", "divided_ok", "rural_at"],
            "posted_limit_kmh": [90.0, 90.0, 70.0],
            "safe_speed_kmh": [50.0, 100.0, 70.0],  # divided already vision-corrected to 100
        }
    )


def test_recommended_limit_is_safe_reference_and_change() -> None:
    out = recommend_limits(_scored()).set_index("segment_id")
    # genuine urban surface road posted 90 -> lower to 50
    assert out.loc["urban_over", "recommended_limit_kmh"] == 50.0
    assert out.loc["urban_over", "recommended_change_kmh"] == -40.0
    # divided road lifted to 100 -> posted 90 already conservative, no reduction
    assert out.loc["divided_ok", "recommended_change_kmh"] == 10.0
    # rural road already at the reference -> no change
    assert out.loc["rural_at", "recommended_change_kmh"] == 0.0


def test_input_not_mutated() -> None:
    scored = _scored()
    before = scored.copy()
    recommend_limits(scored)
    pd.testing.assert_frame_equal(scored, before)
