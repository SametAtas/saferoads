from __future__ import annotations

import json
from pathlib import Path

from saferoads.demo import run_demo


def test_run_demo_returns_existing_named_paths(tmp_path: Path) -> None:
    html_path, geojson_path = run_demo(tmp_path)
    assert html_path.exists()
    assert geojson_path.exists()
    assert html_path.name == "priority_map.html"
    assert geojson_path.name == "segments.geojson"
    assert html_path.parent == tmp_path
    assert geojson_path.parent == tmp_path


def test_run_demo_creates_missing_out_dir(tmp_path: Path) -> None:
    nested = tmp_path / "nested" / "dir"
    assert not nested.exists()
    run_demo(nested)
    assert nested.is_dir()


def test_run_demo_geojson_is_feature_collection_with_n_features(tmp_path: Path) -> None:
    _, geojson_path = run_demo(tmp_path, n=25)
    with geojson_path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    assert data["type"] == "FeatureCollection"
    assert len(data["features"]) == 25


def test_run_demo_html_contains_arch_school_zone_tooltip(tmp_path: Path) -> None:
    html_path, _ = run_demo(tmp_path)
    assert "arch_school_zone" in html_path.read_text(encoding="utf-8")


def test_run_demo_geojson_determinism(tmp_path: Path) -> None:
    # GeoJSON is byte-identical across runs with the same n/seed.
    # Do NOT assert this for the HTML: folium embeds random element ids.
    _, geojson_a = run_demo(tmp_path / "a", n=10, seed=7)
    _, geojson_b = run_demo(tmp_path / "b", n=10, seed=7)
    assert geojson_a.read_bytes() == geojson_b.read_bytes()
