from __future__ import annotations

import json
from pathlib import Path

from saferoads.mapping import build_priority_map, export_geojson, make_synthetic_geometry
from saferoads.score import score_segments
from saferoads.synthetic import make_synthetic_segments


def run_demo(
    out_dir: Path,
    n: int = 25,
    seed: int = 0,
    center_lat: float = 14.5995,
    center_lon: float = 120.9842,
) -> tuple[Path, Path]:
    """Run the full pipeline on synthetic data and write two visual artifacts.

    Default centre (14.5995, 120.9842) is Manila, ADB headquarters --
    an arbitrary demo backdrop for synthetic geometry; swapped for a real
    bounding box in Task 6. Creates out_dir (and parents) if it does not
    exist. Returns (html_path, geojson_path). No network; no external data.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    df = score_segments(make_synthetic_segments(n=n, seed=seed))
    geometry = make_synthetic_geometry(
        list(df["segment_id"]),
        seed=seed,
        center_lat=center_lat,
        center_lon=center_lon,
    )

    html_path = out_dir / "priority_map.html"
    geojson_path = out_dir / "segments.geojson"

    build_priority_map(df, geometry).save(str(html_path))

    with geojson_path.open("w", encoding="utf-8") as fh:
        json.dump(export_geojson(df, geometry), fh, indent=2)

    return html_path, geojson_path
