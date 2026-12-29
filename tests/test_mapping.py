from __future__ import annotations

import copy
import json

import folium
import pandas as pd
import pytest

from saferoads.mapping import (
    SCORE_BAND_COLORS,
    SCORE_BAND_LABELS,
    build_priority_map,
    export_geojson,
    make_synthetic_geometry,
    score_band,
    score_color,
)
from saferoads.score import score_segments
from saferoads.synthetic import make_synthetic_segments


def _make_scored() -> pd.DataFrame:
    return score_segments(make_synthetic_segments(n=3, seed=0))


def _make_geom(df: pd.DataFrame) -> dict[str, list[tuple[float, float]]]:
    return make_synthetic_geometry(
        list(df["segment_id"]), seed=0, center_lat=14.0, center_lon=101.0
    )


# --- Score banding ---

def test_banding_boundaries() -> None:
    scores = pd.Series([0.0, 24.999, 25.0, 49.999, 50.0, 74.999, 75.0, 100.0])
    bands = list(score_band(scores))
    expected = ["low", "low", "moderate", "moderate", "high", "high", "critical", "critical"]
    assert bands == expected


def test_color_agrees_with_band() -> None:
    scores = pd.Series([0.0, 24.999, 25.0, 49.999, 50.0, 74.999, 75.0, 100.0])
    label_to_color = dict(zip(SCORE_BAND_LABELS, SCORE_BAND_COLORS))
    for band, color in zip(score_band(scores), score_color(scores)):
        assert color == label_to_color[band]


def test_archetype_bands() -> None:
    df = _make_scored()
    bands = score_band(df.set_index("segment_id")["speed_safety_score"])
    assert str(bands["arch_school_zone"]) == "moderate"
    assert str(bands["arch_rural_p2w"]) == "moderate"
    assert str(bands["arch_speed_discrepancy"]) == "high"


# --- make_synthetic_geometry ---

def test_make_synthetic_geometry_determinism() -> None:
    ids = ["seg_a", "seg_b"]
    g1 = make_synthetic_geometry(ids, seed=42, center_lat=14.0, center_lon=101.0)
    g2 = make_synthetic_geometry(ids, seed=42, center_lat=14.0, center_lon=101.0)
    assert g1 == g2


def test_make_synthetic_geometry_different_seeds_differ() -> None:
    ids = ["seg_a"]
    g1 = make_synthetic_geometry(ids, seed=0, center_lat=14.0, center_lon=101.0)
    g2 = make_synthetic_geometry(ids, seed=1, center_lat=14.0, center_lon=101.0)
    assert g1 != g2


def test_make_synthetic_geometry_one_entry_per_id() -> None:
    ids = ["a", "b", "c"]
    g = make_synthetic_geometry(ids, seed=0, center_lat=14.0, center_lon=101.0)
    assert set(g.keys()) == set(ids)


def test_make_synthetic_geometry_two_points_per_segment() -> None:
    g = make_synthetic_geometry(["a", "b"], seed=0, center_lat=14.0, center_lon=101.0)
    for pts in g.values():
        assert len(pts) == 2


def test_make_synthetic_geometry_within_01_degrees() -> None:
    center_lat, center_lon = 14.0, 101.0
    g = make_synthetic_geometry(["a", "b", "c"], seed=0, center_lat=center_lat, center_lon=center_lon)
    for pts in g.values():
        for lat, lon in pts:
            assert abs(lat - center_lat) <= 0.1
            assert abs(lon - center_lon) <= 0.1


# --- export_geojson ---

def test_export_geojson_feature_collection_type() -> None:
    df = _make_scored()
    result = export_geojson(df, _make_geom(df))
    assert result["type"] == "FeatureCollection"


def test_export_geojson_one_feature_per_row() -> None:
    df = _make_scored()
    result = export_geojson(df, _make_geom(df))
    assert len(result["features"]) == len(df)


def test_export_geojson_coordinate_order() -> None:
    df = _make_scored()
    geom = _make_geom(df)
    result = export_geojson(df, geom)
    for feature in result["features"]:
        seg_id = feature["properties"]["segment_id"]
        coords = feature["geometry"]["coordinates"]
        for coord, (lat, lon) in zip(coords, geom[seg_id]):
            assert coord == pytest.approx([lon, lat])


def test_export_geojson_arch_school_zone_properties() -> None:
    df = _make_scored()
    result = export_geojson(df, _make_geom(df))
    feat = next(
        f for f in result["features"]
        if f["properties"]["segment_id"] == "arch_school_zone"
    )
    props = feat["properties"]
    assert props["speed_safety_score"] == pytest.approx(45.0, abs=1e-9)
    assert props["score_band"] == "moderate"


def test_export_geojson_json_serializable() -> None:
    df = _make_scored()
    result = export_geojson(df, _make_geom(df))
    json.dumps(result)  # must not raise


def test_export_geojson_raises_on_missing_geometry() -> None:
    df = _make_scored()
    with pytest.raises(ValueError, match="missing from geometry"):
        export_geojson(df, {})


# --- build_priority_map ---

def test_build_priority_map_returns_folium_map() -> None:
    df = _make_scored()
    m = build_priority_map(df, _make_geom(df))
    assert isinstance(m, folium.Map)


def test_build_priority_map_html_content() -> None:
    df = _make_scored()
    m = build_priority_map(df, _make_geom(df))
    html = m.get_root().render()
    assert "#d7191c" in html  # arch_speed_discrepancy is "high" band
    assert "arch_school_zone" in html
    assert "https://tile.openstreetmap.org/{z}/{x}/{y}.png" in html
    assert "OpenStreetMap" in html
    assert "cartocdn.com" not in html


def test_build_priority_map_raises_on_missing_geometry() -> None:
    df = _make_scored()
    with pytest.raises(ValueError, match="missing from geometry"):
        build_priority_map(df, {})


# --- Mutation tests ---

def test_export_geojson_does_not_mutate_inputs() -> None:
    df = _make_scored()
    geom = _make_geom(df)
    df_before = df.copy()
    geom_before = copy.deepcopy(geom)
    export_geojson(df, geom)
    pd.testing.assert_frame_equal(df, df_before)
    assert geom == geom_before


def test_build_priority_map_does_not_mutate_inputs() -> None:
    df = _make_scored()
    geom = _make_geom(df)
    df_before = df.copy()
    geom_before = copy.deepcopy(geom)
    build_priority_map(df, geom)
    pd.testing.assert_frame_equal(df, df_before)
    assert geom == geom_before


# --- Task 5c: legend, popup, title ---

def test_band_legend_html_contains_all_labels_and_colors() -> None:
    from saferoads.mapping import _band_legend_html
    html = _band_legend_html()
    assert html
    assert html.isascii()
    for label in SCORE_BAND_LABELS:
        assert label in html
    for color in SCORE_BAND_COLORS:
        assert color in html


def test_segment_popup_html_arch_school_zone() -> None:
    from saferoads.mapping import _segment_popup_html
    df = _make_scored()
    row = df[df["segment_id"] == "arch_school_zone"].iloc[0]
    band = str(score_band(pd.Series([float(row["speed_safety_score"])])).iloc[0])
    html = _segment_popup_html(row, band)
    assert "45" in html
    assert "pedestrian_priority" in html
    assert "Posted limit" in html
    assert "posted_limit_kmh" not in html


def test_build_priority_map_with_title_and_popup() -> None:
    df = _make_scored()
    geom = _make_geom(df)
    m = build_priority_map(df, geom, title="Test Title")
    html = m.get_root().render()
    assert "Test Title" in html
    assert any(label in html for label in SCORE_BAND_LABELS)
    assert any(color in html for color in SCORE_BAND_COLORS)
    assert "45" in html  # arch_school_zone score in popup


def test_score_band_custom_bounds_localised_banding() -> None:
    """Per-country bounds reband the same scores; default bounds unchanged.

    A score of 45 is "moderate" under the global (25,50,75) bounds but
    "critical" under Maharashtra's calibrated (22.2,30.6,40.6) bounds - the
    localisation the Task 6c calibration produces.
    """
    from saferoads.mapping import CALIBRATED_SCORE_BANDS, score_band, score_color

    scores = pd.Series([45.0])
    assert score_band(scores).iloc[0] == "moderate"  # default global
    mh = CALIBRATED_SCORE_BANDS["maharashtra"]
    assert score_band(scores, mh).iloc[0] == "critical"
    assert score_color(scores, mh).iloc[0] == SCORE_BAND_COLORS[-1]  # dark red


def test_calibrated_score_bands_are_well_formed() -> None:
    """Every calibrated entry is three strictly increasing cut-points."""
    from saferoads.mapping import CALIBRATED_SCORE_BANDS

    for name, bounds in CALIBRATED_SCORE_BANDS.items():
        assert len(bounds) == 3, name
        assert bounds[0] < bounds[1] < bounds[2], name


def test_export_geojson_includes_recommendation_when_present() -> None:
    """recommended_limit_kmh / road_structure flow into GeoJSON properties when present."""
    import pandas as pd
    from saferoads.mapping import export_geojson

    scored = pd.DataFrame({
        "segment_id": ["s1"], "street_context": ["mixed_urban"],
        "posted_limit_kmh": [90.0], "safe_speed_kmh": [50.0], "limit_excess_kmh": [40.0],
        "vru_exposure": [0.7], "risk_flag": [True], "score_misalignment": [40.0],
        "score_exposure": [21.0], "score_speeding": [0.0], "speed_safety_score": [61.0],
        "recommended_limit_kmh": [50.0], "recommended_change_kmh": [-40.0],
        "road_structure": ["undivided"],
    })
    geom = {"s1": [(14.0, 100.0), (14.1, 100.1)]}
    props = export_geojson(scored, geom)["features"][0]["properties"]
    assert props["recommended_limit_kmh"] == 50.0
    assert props["recommended_change_kmh"] == -40.0
    assert props["road_structure"] == "undivided"
    import json
    json.dumps(export_geojson(scored, geom))  # still serialisable
