from __future__ import annotations

import json
import logging
from collections.abc import Mapping

import numpy as np
import pandas as pd

from saferoads.schema import REQUIRED_COLUMNS, validate_segments

logger = logging.getLogger(__name__)

# Overture road-class taxonomy -> our four-class schema. Source: ADB "AI for
# Safer Roads 2026" Data User Guide v1.0 s1.1 - only motorway/trunk/primary/
# secondary were accessed. trunk groups with arterial as a major non-motorway
# through-route; the schema "local" class does not occur in the provided data.
OVERTURE_CLASS_MAP: dict[str, str] = {
    "motorway": "motorway",
    "trunk": "arterial",
    "primary": "arterial",
    "secondary": "collector",
}

# Source property holding the road class. Maharashtra carries Overture "class";
# Thailand carries the analysis "RoadClass". Preference order picks the right
# one per dataset; an explicit config["class_field"] overrides.
CLASS_SOURCE_FIELDS: tuple[str, ...] = ("class", "RoadClass")

# schema float column -> source property. segment_id, functional_class and
# is_urban are derived separately (id from OBJECTID, class via OVERTURE_CLASS_MAP,
# is_urban from LandUse). Units: speeds km/h, Shape_Length metres (the Guide
# says to ignore RoadLength and use Shape_Length).
SEGMENT_SOURCE_MAP: dict[str, str] = {
    "posted_limit_kmh": "SpeedLimit",
    "mean_speed_kmh": "MedianSpeed",
    "p85_speed_kmh": "F85thPercentileSpeed",
    "traffic_intensity": "WeightedSample",
    "length_m": "Shape_Length",
}

# Schema columns with no source in the NDA data; NaN-filled (the pipeline
# degrades gracefully). The exposure redefinition repopulates these downstream;
# dataio does not.
ABSENT_EXPOSURE_COLUMNS: tuple[str, ...] = (
    "intersection_density_per_km",
    "school_proximity_m",
    "market_proximity_m",
    "population_density_per_km2",
    "p2w_share",
)

_NONNEG = ("posted_limit_kmh", "mean_speed_kmh", "p85_speed_kmh", "length_m")


def _features(config: Mapping[str, str]) -> list[dict]:
    """Read the GeoJSON FeatureCollection whose path comes only from config."""
    path = config.get("segments_path")
    if not path:
        raise ValueError("config must provide 'segments_path'")
    with open(path) as fh:
        fc = json.load(fh)
    if not isinstance(fc, dict) or fc.get("type") != "FeatureCollection" or "features" not in fc:
        raise ValueError("source is not a GeoJSON FeatureCollection")
    return fc["features"]


def _class_field(features: list[dict], config: Mapping[str, str]) -> str:
    """Pick the source property holding road class (config override, else detect)."""
    override = config.get("class_field")
    if override:
        return override
    keys = set(features[0].get("properties", {})) if features else set()
    for field in CLASS_SOURCE_FIELDS:
        if field in keys:
            return field
    return CLASS_SOURCE_FIELDS[-1]


def _to_float(value: object) -> float:
    """Coerce a source value to float; non-parseable or missing -> NaN."""
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return float("nan")


def _coerce_dtypes(df: pd.DataFrame) -> pd.DataFrame:
    """Force each column to the schema dtype kind so validation can assume it."""
    for col, kind in REQUIRED_COLUMNS.items():
        if kind == "f":
            df[col] = df[col].astype(float)
        elif kind == "b":
            df[col] = df[col].astype(bool)
        else:
            df[col] = df[col].astype(object)
    return df


def _drop_invalid_rows(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Drop physically impossible rows (negative speed/length, p85 < mean).

    These are per-row source-quality errors; one must not fail a national load
    (NaN comparisons are False, so missing values are kept for graceful
    degradation). Returns the cleaned frame and the dropped-row count.
    """
    bad = pd.Series(False, index=df.index)
    for col in _NONNEG:
        bad = bad | (df[col] < 0)
    bad = bad | (df["p85_speed_kmh"] < df["mean_speed_kmh"])
    return df[~bad].reset_index(drop=True), int(bad.sum())


def load_segments(config: Mapping[str, str]) -> pd.DataFrame:
    """Load the NDA road network GeoJSON into the 13-field segment schema.

    Path comes only from config["segments_path"] (never hardcoded). Maps the
    eight supported fields, NaN-fills the five absent exposure columns, drops
    out-of-taxonomy classes and physically-impossible rows with a logged count,
    and guarantees the returned frame passes validate_segments. Raises
    ValueError on a structurally malformed source (no path, not a
    FeatureCollection, or any feature missing OBJECTID).
    """
    features = _features(config)
    class_field = _class_field(features, config)
    rows: list[dict] = []
    missing_id = 0
    dropped_class = 0
    for feat in features:
        prop = feat.get("properties", {})
        if prop.get("OBJECTID") is None:
            missing_id += 1
            continue
        road_class = OVERTURE_CLASS_MAP.get(str(prop.get(class_field) or "").lower())
        if road_class is None:
            dropped_class += 1
            continue
        row: dict[str, object] = {
            "segment_id": str(prop["OBJECTID"]),
            "functional_class": road_class,
            "is_urban": prop.get("LandUse") == "URBAN",
        }
        for col, src in SEGMENT_SOURCE_MAP.items():
            row[col] = _to_float(prop.get(src))
        for col in ABSENT_EXPOSURE_COLUMNS:
            row[col] = np.nan
        rows.append(row)
    if missing_id:
        raise ValueError(f"{missing_id} feature(s) missing OBJECTID; cannot key segments")

    df = _coerce_dtypes(pd.DataFrame(rows, columns=list(REQUIRED_COLUMNS)))
    df, dropped_quality = _drop_invalid_rows(df)
    if dropped_class:
        logger.info("dropped %d section(s) with out-of-taxonomy road class", dropped_class)
    if dropped_quality:
        logger.info("dropped %d section(s) failing physical invariants (negative or p85<mean)", dropped_quality)
    logger.info("exposure layers absent in source, NaN-filled: %s", ", ".join(ABSENT_EXPOSURE_COLUMNS))

    problems = validate_segments(df)
    if problems:
        raise ValueError("loaded frame failed validation: " + "; ".join(problems))
    return df


def _flatten_line(geometry: dict) -> list[tuple[float, float]]:
    """Return ordered (lat, lon) points from a (Multi)LineString geometry.

    GeoJSON stores [lon, lat]; folium and the mapping module want lat first.
    """
    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if gtype == "LineString":
        pts = coords
    elif gtype == "MultiLineString":
        pts = [pt for part in coords for pt in part]
    else:
        pts = []
    return [(float(lat), float(lon)) for lon, lat in pts]


def load_geometry(config: Mapping[str, str]) -> dict[str, list[tuple[float, float]]]:
    """Map segment_id -> [(lat, lon), ...] for the same mappable sections.

    Keyed by OBJECTID (str) so it lines up with load_segments. Sections with
    fewer than two points are skipped.
    """
    features = _features(config)
    class_field = _class_field(features, config)
    out: dict[str, list[tuple[float, float]]] = {}
    for feat in features:
        prop = feat.get("properties", {})
        if prop.get("OBJECTID") is None:
            continue
        if str(prop.get(class_field) or "").lower() not in OVERTURE_CLASS_MAP:
            continue
        points = _flatten_line(feat.get("geometry") or {})
        if len(points) >= 2:
            out[str(prop["OBJECTID"])] = points
    return out
