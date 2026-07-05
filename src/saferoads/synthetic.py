from __future__ import annotations

import numpy as np
import pandas as pd

# Minimum segments required so every archetype appears exactly once.
_MIN_N: int = 3

_FUNCTIONAL_CLASSES: list[str] = ["motorway", "arterial", "collector", "local"]

# Fixed archetype rows that embody the three risk scenarios the model must catch.
# Values are deliberately chosen to be distinguishable, not sampled from a distribution.
_ARCHETYPE_ROWS: list[dict[str, object]] = [
    {
        # School zone with posted limit double the 30 km/h pedestrian-survivable threshold.
        "segment_id": "arch_school_zone",
        "posted_limit_kmh": 60.0,
        "mean_speed_kmh": 52.0,
        "p85_speed_kmh": 59.0,
        "traffic_intensity": 500.0,
        "functional_class": "collector",
        "is_urban": True,
        "intersection_density_per_km": 3.0,
        "length_m": 300.0,
        "school_proximity_m": 40.0,   # 40 m from school entrance
        "market_proximity_m": 800.0,
        "population_density_per_km2": 4000.0,
        "p2w_share": 0.05,
    },
    {
        # Arterial where operating speed is ~4x below the posted limit,
        # indicating heavy informal activity compressing observed flow.
        "segment_id": "arch_speed_discrepancy",
        "posted_limit_kmh": 80.0,
        "mean_speed_kmh": 22.0,    # market friction drives actual speed down
        "p85_speed_kmh": 30.0,
        "traffic_intensity": 1200.0,
        "functional_class": "arterial",
        "is_urban": True,
        "intersection_density_per_km": 7.0,
        "length_m": 1200.0,
        "school_proximity_m": 500.0,
        "market_proximity_m": 80.0,  # market immediately adjacent
        "population_density_per_km2": 6000.0,
        "p2w_share": 0.12,
    },
    {
        # Rural arterial with 35% powered-two-wheeler share; posted limit
        # above the 70 km/h head-on survivable threshold raises extreme VRU risk.
        "segment_id": "arch_rural_p2w",
        "posted_limit_kmh": 90.0,
        "mean_speed_kmh": 78.0,
        "p85_speed_kmh": 88.0,
        "traffic_intensity": 280.0,
        "functional_class": "arterial",
        "is_urban": False,
        "intersection_density_per_km": 0.4,
        "length_m": 2500.0,
        "school_proximity_m": 2000.0,
        "market_proximity_m": 1500.0,
        "population_density_per_km2": 180.0,
        "p2w_share": 0.35,   # 35% PTW share
    },
]


def _random_row(i: int, rng: np.random.Generator) -> dict[str, object]:
    """Return one unremarkable synthetic segment drawn from the given RNG state.

    All values are constructed to satisfy validate_segments constraints:
    speeds non-negative, p85 >= mean, p2w_share in [0, 1], known functional_class.
    """
    mean_speed = float(rng.uniform(20.0, 55.0))
    p85_speed = mean_speed + float(rng.uniform(4.0, 18.0))
    return {
        "segment_id": f"seg_{i:04d}",
        "posted_limit_kmh": float(rng.choice([30.0, 50.0, 60.0, 70.0, 80.0])),
        "mean_speed_kmh": round(mean_speed, 2),
        "p85_speed_kmh": round(p85_speed, 2),
        "traffic_intensity": float(rng.uniform(100.0, 2000.0)),
        "functional_class": str(rng.choice(_FUNCTIONAL_CLASSES)),
        "is_urban": bool(rng.integers(0, 2)),
        "intersection_density_per_km": float(rng.uniform(0.0, 8.0)),
        "length_m": float(rng.uniform(100.0, 3000.0)),
        "school_proximity_m": float(rng.uniform(100.0, 2000.0)),
        "market_proximity_m": float(rng.uniform(100.0, 2000.0)),
        "population_density_per_km2": float(rng.uniform(100.0, 8000.0)),
        "p2w_share": float(rng.uniform(0.01, 0.24)),
    }


def make_synthetic_segments(n: int, seed: int) -> pd.DataFrame:
    """Return a DataFrame of n valid synthetic road segments.

    The first three rows are fixed archetypes: school zone over-posted,
    speed-discrepancy corridor, and rural high-p2w arterial. Remaining rows
    are seeded-random unremarkable segments. Always passes validate_segments.

    n must be >= 3 (one row per archetype). seed controls all randomness.
    """
    if n < _MIN_N:
        raise ValueError(
            f"n must be >= {_MIN_N} (one row per archetype); got {n}"
        )
    rng = np.random.default_rng(seed)
    rows: list[dict[str, object]] = list(_ARCHETYPE_ROWS)
    rows.extend(_random_row(i, rng) for i in range(n - _MIN_N))
    df = pd.DataFrame(rows)
    df["is_urban"] = df["is_urban"].astype(bool)
    return df
