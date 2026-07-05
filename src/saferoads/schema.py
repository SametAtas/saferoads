from __future__ import annotations

import pandas as pd

# Single source of truth for column presence and dtype kind across the pipeline.
# 'f' = floating-point, 'O' = object (string), 'b' = bool.
REQUIRED_COLUMNS: dict[str, str] = {
    "segment_id": "O",
    "posted_limit_kmh": "f",
    "mean_speed_kmh": "f",
    "p85_speed_kmh": "f",
    "traffic_intensity": "f",
    "functional_class": "O",
    "is_urban": "b",
    "intersection_density_per_km": "f",
    "length_m": "f",
    "school_proximity_m": "f",
    "market_proximity_m": "f",
    "population_density_per_km2": "f",
    "p2w_share": "f",
}

_VALID_FUNCTIONAL_CLASSES: frozenset[str] = frozenset(
    {"motorway", "arterial", "collector", "local"}
)

# Speed and length columns that must be non-negative.
_NONNEG_COLS: tuple[str, ...] = (
    "posted_limit_kmh",
    "mean_speed_kmh",
    "p85_speed_kmh",
    "length_m",
)


def _check_columns(df: pd.DataFrame) -> list[str]:
    """Check that every required column exists and has the expected dtype kind."""
    problems: list[str] = []
    for col, kind in REQUIRED_COLUMNS.items():
        if col not in df.columns:
            problems.append(f"missing column: {col}")
        elif df[col].dtype.kind != kind:
            problems.append(
                f"column '{col}': expected dtype kind '{kind}',"
                f" got '{df[col].dtype.kind}'"
            )
    return problems


def _check_numeric_bounds(df: pd.DataFrame) -> list[str]:
    """Check non-negativity constraints, p85 >= mean, and p2w_share range.

    Only validates columns that are present and have the correct dtype kind,
    so this can run after or independently of _check_columns.
    """
    problems: list[str] = []
    for col in _NONNEG_COLS:
        if col in df.columns and df[col].dtype.kind == "f":
            if (df[col] < 0).any():
                problems.append(f"column '{col}' contains negative values")
    p85_ok = (
        "p85_speed_kmh" in df.columns
        and "mean_speed_kmh" in df.columns
        and df["p85_speed_kmh"].dtype.kind == "f"
        and df["mean_speed_kmh"].dtype.kind == "f"
    )
    if p85_ok and (df["p85_speed_kmh"] < df["mean_speed_kmh"]).any():
        problems.append("p85_speed_kmh is less than mean_speed_kmh in some rows")
    p2w_ok = "p2w_share" in df.columns and df["p2w_share"].dtype.kind == "f"
    if p2w_ok and ((df["p2w_share"] < 0) | (df["p2w_share"] > 1)).any():
        problems.append("p2w_share contains values outside [0, 1]")
    return problems


def _check_categoricals(df: pd.DataFrame) -> list[str]:
    """Check that functional_class contains only the four recognised road types."""
    problems: list[str] = []
    if "functional_class" in df.columns:
        unknown = (
            set(df["functional_class"].dropna().unique())
            - _VALID_FUNCTIONAL_CLASSES
        )
        if unknown:
            problems.append(
                f"unknown functional_class values: {sorted(unknown)}"
            )
    return problems


def validate_segments(df: pd.DataFrame) -> list[str]:
    """Return human-readable problems found in df; empty list means the frame is valid.

    Checks performed: required columns present with correct dtype kind,
    non-negative speeds and lengths, p85 >= mean speed, p2w_share in [0, 1],
    and functional_class limited to motorway | arterial | collector | local.
    """
    problems: list[str] = []
    problems.extend(_check_columns(df))
    problems.extend(_check_numeric_bounds(df))
    problems.extend(_check_categoricals(df))
    return problems
