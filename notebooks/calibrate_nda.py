"""Architect spike: Maharashtra real output + a calibration report for both
countries. NOT a deliverable module. No NDA rows printed (aggregates only);
maps/geojson go to gitignored outputs/.

Produces:
  - outputs/maharashtra_priority_map.html (high+critical, real geometry)
  - a calibration report: score distributions per country, current band /
    flag rates, and PERCENTILE-BASED band cut-point recommendations for human
    review (we do not silently retune constants).
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from saferoads.score import score_segments
from saferoads.mapping import SCORE_BAND_COLORS, SCORE_BAND_LABELS

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data" / "nda"
OUT = HERE.parent / "outputs"
CMAP = {"motorway": "motorway", "trunk": "arterial", "primary": "arterial", "secondary": "collector"}

W_PED, W_P2W, SCORE_W_EXP = 0.5, 0.5, 0.3


def maharashtra_p2w_national() -> float:
    con = sqlite3.connect(str(DATA / "Archive" / "Road_Safety_Performance_Indicators__Maharashtra_(Feature).gpkg"))
    spi = [r[0] for r in con.execute("SELECT AllRidersSPI FROM Boundaries_4helmet") if r[0] is not None]
    con.close()
    # AllRidersSPI read as helmet-compliance (higher = safer); vulnerability = 1 - SPI
    return float(np.clip(1.0 - np.mean(spi), 0, 1))


def thailand_p2w_by_province() -> dict[str, float]:
    con = sqlite3.connect(str(DATA / "Archive" / "Road_Safety_Performance_Indicators__Thailand_(Feature).gpkg"))
    rows = con.execute("SELECT ADMIN_ID1, overall_helmet_use_pct FROM Thailand_Province_Boundaries").fetchall()
    con.close()
    vals = [h for _, h in rows if h is not None]
    nat = float(np.mean([(100 - h) / 100 for h in vals]))
    out = {a: (nat if h is None else float(np.clip((100 - h) / 100, 0, 1))) for a, h in rows}
    out["__nat__"] = nat
    return out


def load_country(country: str, want_geometry: bool) -> tuple[pd.DataFrame, dict | None]:
    if country == "maharashtra":
        path = DATA / "ADB_Innovation_Maharashtra.geojson"
        class_field, p2w_nat, prov = "class", maharashtra_p2w_national(), None
    else:
        path = DATA / "ADB_Innovation_Thailand.geojson"
        class_field, p2w_nat, prov = "RoadClass", None, thailand_p2w_by_province()
    rows, geom, pexp = [], {}, {}
    for f in json.load(open(path))["features"]:
        p = f["properties"]
        if p.get("AnalysisStatus") != "Valid":
            continue
        rc = (p.get(class_field) or "").lower()
        if rc not in CMAP:
            continue
        sl = p.get("SpeedLimit")
        if sl is None or p.get("MedianSpeed") is None:
            continue
        try:
            posted = float(sl)
        except (TypeError, ValueError):
            continue
        sid = str(p["OBJECTID"])
        urban = (p.get("LandUse") == "URBAN")
        rows.append({
            "segment_id": sid, "posted_limit_kmh": posted,
            "mean_speed_kmh": float(p["MedianSpeed"]), "p85_speed_kmh": float(p["F85thPercentileSpeed"]),
            "traffic_intensity": float(p.get("WeightedSample") or 0), "functional_class": CMAP[rc],
            "is_urban": urban, "intersection_density_per_km": np.nan,
            "length_m": float(p.get("Shape_Length") or 0), "school_proximity_m": np.nan,
            "market_proximity_m": np.nan, "population_density_per_km2": np.nan, "p2w_share": np.nan,
        })
        # pedestrian-presence proxy: UrbanPC if present (Maharashtra), else binary urban
        upc = p.get("UrbanPC")
        ped = float(upc) if (upc is not None) else float(urban)
        if country == "maharashtra":
            p2w_v = p2w_nat
        else:
            p2w_v = prov.get(p.get("ProvinceID"), prov["__nat__"])
        pexp[sid] = float(np.clip(W_PED * ped + W_P2W * p2w_v, 0, 1))
        if want_geometry:
            geom[sid] = [(lat, lon) for lon, lat in f["geometry"]["coordinates"]]
    df = pd.DataFrame(rows)
    df = df[(df.p85_speed_kmh >= df.mean_speed_kmh) & (df.mean_speed_kmh >= 0)].reset_index(drop=True)
    s = score_segments(df)
    exp = s.segment_id.map(pexp).astype(float)
    s["score_exposure_a"] = 100 * SCORE_W_EXP * exp
    s["score_a"] = (s.score_misalignment + s.score_exposure_a + s.score_speeding).clip(0, 100)
    s["flag_a"] = (s.limit_excess_kmh > 0) & (exp >= 0.25)
    geom = {sid: geom[sid] for sid in s.segment_id} if want_geometry else None
    return s, geom


def render_priority(country: str, s: pd.DataFrame, geom: dict, cut_high: float) -> tuple[Path, int]:
    import folium, statistics as st
    band_color = dict(zip(SCORE_BAND_LABELS, SCORE_BAND_COLORS))
    feats = []
    for _, r in s[s.score_a >= cut_high].iterrows():
        coords = [[round(lon, 5), round(lat, 5)] for lat, lon in geom[r.segment_id]]
        col = band_color["critical"] if r.score_a >= 75 else band_color["high"]
        feats.append({"type": "Feature", "properties": {"score": round(r.score_a, 1), "color": col,
                      "context": r.street_context, "posted": r.posted_limit_kmh, "safe": r.safe_speed_kmh},
                      "geometry": {"type": "LineString", "coordinates": coords}})
    pts = [c for f in feats for c in f["geometry"]["coordinates"]]
    m = folium.Map(location=[st.mean(p[1] for p in pts), st.mean(p[0] for p in pts)],
                   zoom_start=7, tiles="cartodbpositron")
    folium.GeoJson({"type": "FeatureCollection", "features": feats},
                   style_function=lambda x: {"color": x["properties"]["color"], "weight": 3, "opacity": 0.8},
                   tooltip=folium.GeoJsonTooltip(fields=["context", "posted", "safe", "score"])).add_to(m)
    out = OUT / f"{country}_priority_map.html"
    m.save(str(out))
    return out, len(feats)


def report(country: str, s: pd.DataFrame) -> pd.Series:
    n = len(s)
    q = s.score_a.quantile([0.5, 0.8, 0.9, 0.95, 0.99]).round(1)
    bands = pd.cut(s.score_a, [-1, 25, 50, 75, 101], labels=["low", "moderate", "high", "critical"]).value_counts()
    print(f"\n=== {country.upper()} ({n} scored sections) ===")
    print(f"  score p50/p80/p90/p95/p99: {q.tolist()}")
    print(f"  CURRENT bands (cuts 25/50/75): low {bands.get('low',0)} moderate {bands.get('moderate',0)} "
          f"high {bands.get('high',0)} critical {bands.get('critical',0)}")
    print(f"  CURRENT flag rate: {100*s.flag_a.mean():.1f}%  -> worklist of {int(s.flag_a.sum())} (too large)")
    return s.score_a


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    mh, mh_geom = load_country("maharashtra", want_geometry=True)
    th, _ = load_country("thailand", want_geometry=False)
    scores_mh = report("maharashtra", mh)
    scores_th = report("thailand", th)

    combined = pd.concat([scores_mh, scores_th], ignore_index=True)
    # policy-realistic worklist: critical = worst 5%, high = next 15% (top 20% total)
    c_crit, c_high = combined.quantile([0.95, 0.80]).round(1).tolist()
    print("\n=== CALIBRATION RECOMMENDATION (for human approval; constants not auto-changed) ===")
    print(f"  Combined score percentiles drive these. Proposed SCORE_BAND_BOUNDS:")
    print(f"    critical >= {c_crit}  (worst 5% of the network)")
    print(f"    high     >= {c_high}  (next 15% -> top-20% worklist, fundable)")
    print(f"    moderate >= {combined.quantile(0.5).round(1)}  (median)")
    print("  Rationale: references stay (they encode real Safe System targets; the high")
    print("  excess is a genuine over-posting finding confirmed by StreetView). We size the")
    print("  ACTION BANDS by percentile so the worklist is a fundable top slice, not 46%.")
    print("  (ADB p.4.5-3: action thresholds are local and capacity-bound.)")

    cut_high_mh = c_high
    out, k = render_priority("maharashtra", mh, mh_geom, cut_high_mh)
    print(f"\n[artifact] {out.name}: {k} high+critical sections -> {OUT}")


if __name__ == "__main__":
    main()
