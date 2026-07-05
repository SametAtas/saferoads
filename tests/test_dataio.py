from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np
import pytest

from saferoads.dataio import (
    ABSENT_EXPOSURE_COLUMNS,
    OVERTURE_CLASS_MAP,
    load_geometry,
    load_segments,
)
from saferoads.schema import validate_segments

# All fixtures below are invented (synthetic) - never NDA rows.


def _feature(objectid, road_class, landuse, limit, mean, p85, coords, class_key="class"):
    return {
        "type": "Feature",
        "properties": {
            "OBJECTID": objectid,
            class_key: road_class,
            "LandUse": landuse,
            "SpeedLimit": limit,
            "MedianSpeed": mean,
            "F85thPercentileSpeed": p85,
            "WeightedSample": 1000,
            "Shape_Length": 1234.5,
        },
        "geometry": {"type": "LineString", "coordinates": coords},
    }


def _write(tmp_path: Path, features) -> dict[str, str]:
    fc = {"type": "FeatureCollection", "features": features}
    path = tmp_path / "segments.geojson"
    path.write_text(json.dumps(fc))
    return {"segments_path": str(path)}


def _base_features():
    return [
        _feature(1, "primary", "URBAN", 60, 58, 70, [[100.0, 14.0], [100.1, 14.1]]),
        _feature(2, "secondary", "RURAL", 90, 80, 95, [[101.0, 15.0], [101.2, 15.2]]),
    ]


def test_load_maps_fields_and_classes(tmp_path: Path) -> None:
    df = load_segments(_write(tmp_path, _base_features())).set_index("segment_id")
    # urban primary -> arterial; rural secondary -> collector
    assert df.loc["1", "functional_class"] == "arterial"
    assert df.loc["2", "functional_class"] == "collector"
    assert df.loc["1", "is_urban"] is np.True_ or bool(df.loc["1", "is_urban"]) is True
    assert bool(df.loc["2", "is_urban"]) is False
    assert df.loc["1", "posted_limit_kmh"] == 60.0
    assert df.loc["1", "length_m"] == 1234.5
    for col in ABSENT_EXPOSURE_COLUMNS:
        assert df[col].isna().all()


def test_loaded_frame_passes_validation(tmp_path: Path) -> None:
    df = load_segments(_write(tmp_path, _base_features()))
    assert validate_segments(df) == []
    assert df["is_urban"].dtype.kind == "b"


def test_null_speed_row_kept_as_nan(tmp_path: Path) -> None:
    feats = _base_features() + [
        _feature(3, "primary", "URBAN", None, None, None, [[100.0, 14.0], [100.1, 14.0]])
    ]
    df = load_segments(_write(tmp_path, feats)).set_index("segment_id")
    assert "3" in df.index  # retained, not dropped
    assert np.isnan(df.loc["3", "posted_limit_kmh"])
    assert validate_segments(load_segments(_write(tmp_path, feats))) == []


def test_out_of_taxonomy_class_dropped_and_logged(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    feats = _base_features() + [
        _feature(9, "residential", "URBAN", 50, 40, 55, [[100.0, 14.0], [100.1, 14.0]])
    ]
    with caplog.at_level(logging.INFO):
        df = load_segments(_write(tmp_path, feats))
    assert "residential" not in OVERTURE_CLASS_MAP
    assert set(df["segment_id"]) == {"1", "2"}
    assert any("out-of-taxonomy" in r.message for r in caplog.records)


def test_physically_impossible_rows_dropped_not_raised(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    feats = _base_features() + [
        _feature(7, "primary", "URBAN", 50, -5, 60, [[100.0, 14.0], [100.1, 14.0]]),  # negative mean
        _feature(8, "primary", "URBAN", 50, 70, 40, [[100.0, 14.0], [100.1, 14.0]]),  # p85 < mean
    ]
    with caplog.at_level(logging.INFO):
        df = load_segments(_write(tmp_path, feats))
    assert set(df["segment_id"]) == {"1", "2"}  # 7 and 8 dropped
    assert validate_segments(df) == []
    assert any("physical invariants" in r.message for r in caplog.records)


def test_missing_objectid_raises(tmp_path: Path) -> None:
    bad = _feature(None, "primary", "URBAN", 60, 58, 70, [[100.0, 14.0], [100.1, 14.0]])
    bad["properties"]["OBJECTID"] = None
    with pytest.raises(ValueError, match="OBJECTID"):
        load_segments(_write(tmp_path, _base_features() + [bad]))


def test_path_only_from_config(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="segments_path"):
        load_segments({})
    with pytest.raises(ValueError, match="FeatureCollection"):
        path = tmp_path / "x.geojson"
        path.write_text(json.dumps({"type": "Feature"}))
        load_segments({"segments_path": str(path)})


def test_class_field_autodetect_roadclass(tmp_path: Path) -> None:
    # Thailand-style source: class lives in 'RoadClass', no 'class' key
    feats = [_feature(5, "trunk", "URBAN", 80, 70, 88, [[103.0, 14.0], [103.1, 14.1]], class_key="RoadClass")]
    df = load_segments(_write(tmp_path, feats)).set_index("segment_id")
    assert df.loc["5", "functional_class"] == "arterial"  # trunk -> arterial


def test_load_geometry_matches_segments(tmp_path: Path) -> None:
    config = _write(tmp_path, _base_features())
    seg_ids = set(load_segments(config)["segment_id"])
    geom = load_geometry(config)
    assert set(geom) == seg_ids
    for pts in geom.values():
        assert len(pts) >= 2
        assert all(len(p) == 2 for p in pts)
    # GeoJSON [lon, lat] -> (lat, lon): segment 1 first point is (14.0, 100.0)
    assert geom["1"][0] == (14.0, 100.0)
