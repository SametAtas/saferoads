from __future__ import annotations

import numpy as np
import pandas as pd
import folium

# Green/orange/red drawn from ColorBrewer RdYlGn (reversed), plus a darker
# red for the critical band; accessible to deuteranopes when line weight
# reinforces colour.
SCORE_BAND_BOUNDS: tuple[float, float, float] = (25.0, 50.0, 75.0)
SCORE_BAND_LABELS: tuple[str, ...] = ("low", "moderate", "high", "critical")
SCORE_BAND_COLORS: tuple[str, ...] = ("#1a9641", "#fdae61", "#d7191c", "#67001f")

# Per-jurisdiction action-band lower bounds, calibrated to each network's own
# score distribution (Task 6c) so "high"+"critical" is a fundable top ~20% of
# THAT country's roads, not a global cut. ADB RETA 5620 p.4.5-3: action
# thresholds are local and capacity-bound. Bounds are (moderate, high,
# critical) = the 50th / 80th / 95th score percentiles of the loaded network.
# The Safe System reference speeds are NOT changed; only the action bands are
# localised. "default" preserves the synthetic-demo banding.
CALIBRATED_SCORE_BANDS: dict[str, tuple[float, float, float]] = {
    "default": SCORE_BAND_BOUNDS,
    "maharashtra": (22.2, 30.6, 40.6),
    "thailand": (41.5, 59.5, 69.0),
}


def score_band(
    scores: pd.Series,
    bounds: tuple[float, float, float] = SCORE_BAND_BOUNDS,
) -> pd.Series:
    """Label from SCORE_BAND_LABELS per score; lower bound inclusive.

    bounds are the (moderate, high, critical) lower cut-points. Defaults to the
    global SCORE_BAND_BOUNDS; pass a CALIBRATED_SCORE_BANDS entry for per-country
    action banding.
    """
    bins = [-float("inf"), *bounds, float("inf")]
    return pd.cut(
        scores,
        bins=bins,
        labels=list(SCORE_BAND_LABELS),
        right=False,
    ).astype(str)


def score_color(
    scores: pd.Series,
    bounds: tuple[float, float, float] = SCORE_BAND_BOUNDS,
) -> pd.Series:
    """Hex colour from SCORE_BAND_COLORS for each score, same banding as score_band."""
    label_to_color: dict[str, str] = dict(zip(SCORE_BAND_LABELS, SCORE_BAND_COLORS))
    return score_band(scores, bounds).map(label_to_color)


def make_synthetic_geometry(
    segment_ids: list[str],
    seed: int,
    center_lat: float,
    center_lon: float,
) -> dict[str, list[tuple[float, float]]]:
    """Return deterministic two-point polylines in (lat, lon) order within 0.1 deg of centre.

    Convention follows folium PolyLine (lat first). export_geojson reverses
    to [lon, lat] per RFC 7946.
    """
    rng = np.random.default_rng(seed)
    result: dict[str, list[tuple[float, float]]] = {}
    for seg_id in segment_ids:
        offsets = rng.uniform(-0.1, 0.1, size=(2, 2))
        result[seg_id] = [
            (center_lat + float(offsets[0, 0]), center_lon + float(offsets[0, 1])),
            (center_lat + float(offsets[1, 0]), center_lon + float(offsets[1, 1])),
        ]
    return result


def _segment_properties(row: pd.Series, band: str) -> dict[str, object]:
    """Build the GeoJSON properties dict for one scored segment row.

    Recommendation and vision columns (recommended_limit_kmh,
    recommended_change_kmh, road_structure) are included when present, so the
    real GIS layer carries the prescriptive output without changing the
    synthetic-demo contract.
    """
    props: dict[str, object] = {
        "segment_id": str(row["segment_id"]),
        "street_context": str(row["street_context"]),
        "posted_limit_kmh": float(row["posted_limit_kmh"]),
        "safe_speed_kmh": float(row["safe_speed_kmh"]),
        "limit_excess_kmh": float(row["limit_excess_kmh"]),
        "vru_exposure": float(row["vru_exposure"]),
        "risk_flag": bool(row["risk_flag"]),  # Python bool; numpy bool breaks json.dumps
        "score_misalignment": float(row["score_misalignment"]),
        "score_exposure": float(row["score_exposure"]),
        "score_speeding": float(row["score_speeding"]),
        "speed_safety_score": float(row["speed_safety_score"]),
        "score_band": band,
    }
    for opt, conv in (("recommended_limit_kmh", float),
                      ("recommended_change_kmh", float),
                      ("road_structure", str)):
        if opt in row.index and pd.notna(row[opt]):
            props[opt] = conv(row[opt])
    return props


def export_geojson(
    scored: pd.DataFrame,
    geometry: dict[str, list[tuple[float, float]]],
) -> dict:
    """Return a GeoJSON FeatureCollection dict; caller writes to disk.

    Raises ValueError listing all segment_ids absent from geometry.
    Input frames are never mutated.
    """
    missing = [sid for sid in scored["segment_id"] if sid not in geometry]
    if missing:
        raise ValueError(f"segment_ids missing from geometry: {missing}")
    bands = score_band(scored["speed_safety_score"]).reset_index(drop=True)
    scored_r = scored.reset_index(drop=True)
    features = []
    for i in range(len(scored_r)):
        row = scored_r.iloc[i]
        seg_id = row["segment_id"]
        # GeoJSON coordinate order is [lon, lat] per RFC 7946,
        # reversed from the folium (lat, lon) convention stored in geometry.
        coordinates = [[float(pt[1]), float(pt[0])] for pt in geometry[seg_id]]
        features.append({
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": coordinates},
            "properties": _segment_properties(row, str(bands.iloc[i])),
        })
    return {"type": "FeatureCollection", "features": features}


def _band_legend_html() -> str:
    """Return a fixed-position legend div for the four score bands.

    Self-contained inline styles; no external CSS or JS. ASCII only.
    Band labels, colours, and ranges are derived from SCORE_BAND_LABELS,
    SCORE_BAND_COLORS, and SCORE_BAND_BOUNDS so a recalibration of the bands
    (Task 6) propagates here automatically.
    """
    # Lower edge of each band (inclusive); upper edge displayed as the next
    # band's lower edge minus one, with the top band running to 100.
    lowers = (0.0, *SCORE_BAND_BOUNDS)
    uppers = tuple(int(b) - 1 for b in SCORE_BAND_BOUNDS) + (100,)
    entries = [
        (label, f"{int(lo)}-{up}", col)
        for label, lo, up, col in zip(
            SCORE_BAND_LABELS, lowers, uppers, SCORE_BAND_COLORS
        )
    ]
    rows = "".join(
        f'<tr><td style="background:{col};width:16px;height:12px;border:1px solid #555"></td>'
        f'<td style="padding:1px 6px">{label} ({score_range})</td></tr>'
        for label, score_range, col in entries
    )
    header = (
        '<div style="position:fixed;bottom:30px;left:30px;z-index:1000;'
        'background:white;padding:8px 12px;border:1px solid #999;'
        'border-radius:4px;font-size:13px;font-family:sans-serif">'
        '<b>Speed Safety Score</b>'
        '<table style="margin-top:4px;border-collapse:collapse">'
    )
    return header + rows + "</table></div>"


def _segment_popup_html(row: pd.Series, band: str) -> str:
    """Return a compact HTML popup table for one scored segment.

    Uses plain-word labels (e.g. "Posted limit") so a policy audience
    can read it without knowing the column-naming convention.
    """
    risk_text = "YES" if row["risk_flag"] else "no"
    score = round(float(row["speed_safety_score"]), 1)
    rows_html = "".join(
        f'<tr><th style="text-align:left;padding:2px 8px 2px 0">{label}</th>'
        f'<td style="padding:2px 0">{value}</td></tr>'
        for label, value in [
            ("Segment", str(row["segment_id"])),
            ("Context", str(row["street_context"])),
            ("Posted limit (km/h)", int(row["posted_limit_kmh"])),
            ("Safe speed (km/h)", int(row["safe_speed_kmh"])),
            ("Speed Safety Score", f"{score} ({band})"),
            ("Misalignment", round(float(row["score_misalignment"]), 1)),
            ("Exposure", round(float(row["score_exposure"]), 1)),
            ("Speeding", round(float(row["score_speeding"]), 1)),
            ("Risk flagged", risk_text),
        ]
    )
    return (
        '<table style="font-size:13px;font-family:sans-serif;border-collapse:collapse">'
        + rows_html
        + "</table>"
    )


def build_priority_map(
    scored: pd.DataFrame,
    geometry: dict[str, list[tuple[float, float]]],
    zoom_start: int = 12,
    title: str | None = None,
) -> folium.Map:
    """Return a folium Map with one coloured PolyLine per segment.

    Centres on the mean of all geometry points. Line weight is 6 for flagged
    segments and 3 for unflagged. Raises ValueError listing all segment_ids
    absent from geometry. Input frames are never mutated.
    """
    missing = [sid for sid in scored["segment_id"] if sid not in geometry]
    if missing:
        raise ValueError(f"segment_ids missing from geometry: {missing}")
    all_points = [pt for pts in geometry.values() for pt in pts]
    center_lat = float(np.mean([pt[0] for pt in all_points]))
    center_lon = float(np.mean([pt[1] for pt in all_points]))
    # OpenStreetMap standard tiles need no API key. CartoDB basemaps now
    # return an "API KEY REQUIRED" image unless a key is supplied.
    m = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=zoom_start,
        tiles="OpenStreetMap",
    )
    m.get_root().html.add_child(folium.Element(_band_legend_html()))
    if title is not None:
        m.get_root().html.add_child(folium.Element(
            f'<div style="position:fixed;top:10px;left:50%;'
            f'transform:translateX(-50%);z-index:1000;'
            f'background:rgba(255,255,255,0.9);padding:6px 16px;'
            f'border:1px solid #999;border-radius:4px;'
            f'font-size:15px;font-family:sans-serif;font-weight:bold">{title}</div>'
        ))
    colors = score_color(scored["speed_safety_score"]).reset_index(drop=True)
    bands = score_band(scored["speed_safety_score"]).reset_index(drop=True)
    scored_r = scored.reset_index(drop=True)
    for i in range(len(scored_r)):
        row = scored_r.iloc[i]
        seg_id = row["segment_id"]
        weight = 6 if row["risk_flag"] else 3
        tooltip = (
            f"{seg_id} | {row['street_context']} | "
            f"{str(bands.iloc[i])} | {round(float(row['speed_safety_score']), 1)}"
        )
        popup = folium.Popup(
            _segment_popup_html(row, str(bands.iloc[i])), max_width=300
        )
        line = folium.PolyLine(
            locations=geometry[seg_id],
            color=str(colors.iloc[i]),
            weight=weight,
            tooltip=tooltip,
        )
        line.add_child(popup)
        line.add_to(m)
    return m
