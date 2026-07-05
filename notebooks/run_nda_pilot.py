"""Architect exploration spike: real NDA output for Thailand.

NOT a deliverable module (lives in notebooks/, not unit-tested). It exists to
produce a REAL scored map from the NDA data and to de-risk the Task 6 spec by
proving recommendation A end to end before the coder implements the tested
adapter. No NDA rows are printed; only aggregate distributions. The map and
GeoJSON are written to outputs/ (gitignored).

Pipeline:
  real GeoJSON -> 13-col schema (8 real fields, exposure left NaN so context
  inference stays clean) -> score_segments (real misalignment + speeding) ->
  recommendation-A exposure overlay (urban presence + province helmet/P2W
  vulnerability) -> revised 0-100 score -> folium map + GeoJSON + summary.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from saferoads.score import score_segments
from saferoads.mapping import build_priority_map, export_geojson, score_band

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data" / "nda"
OUT = HERE.parent / "outputs"
GEOJSON = DATA / "ADB_Innovation_Thailand.geojson"
GPKG = DATA / "Archive" / "Road_Safety_Performance_Indicators__Thailand_(Feature).gpkg"

# Overture class taxonomy -> our 4-class schema (ADB Data User Guide s1.1:
# only motorway/trunk/primary/secondary were accessed). trunk groups with
# arterial as a major non-motorway through-route; no schema "local" occurs.
OVERTURE_CLASS_MAP = {
    "motorway": "motorway",
    "trunk": "arterial",
    "primary": "arterial",
    "secondary": "collector",
}

# Exposure (recommendation A) weights, provisional. Conflict subindex dropped
# (no intersection-density source NDA-only); pedestrian-presence and P2W
# vulnerability renormalised to sum to 1.0.
W_PED_PRESENCE = 0.5
W_P2W_VULN = 0.5
EXPOSURE_FLAG_THRESHOLD = 0.25  # mirrors risk.py
SCORE_WEIGHT_EXPOSURE = 0.3     # mirrors score.py


def load_province_p2w() -> dict[str, float]:
    """ADMIN_ID1 -> P2W vulnerability in [0,1] from province helmet non-use.

    overall_helmet_use_pct is rider protection; (100 - it)/100 is the
    unprotected share -> a coarse, province-level P2W vulnerability proxy.
    Directly serves the brief's explicit powered-two-wheeler focus.
    """
    con = sqlite3.connect(GPKG)
    rows = con.execute(
        "SELECT ADMIN_ID1, overall_helmet_use_pct FROM Thailand_Province_Boundaries"
    ).fetchall()
    con.close()
    out: dict[str, float] = {}
    vals = [h for _, h in rows if h is not None]
    national = float(np.mean([(100.0 - h) / 100.0 for h in vals]))
    for admin_id, helmet in rows:
        out[admin_id] = national if helmet is None else float(min(max((100.0 - helmet) / 100.0, 0.0), 1.0))
    out["__national__"] = national
    return out


def build_frame() -> tuple[pd.DataFrame, dict, dict[str, float]]:
    with open(GEOJSON) as fh:
        fc = json.load(fh)
    p2w = load_province_p2w()
    rows: list[dict] = []
    geometry: dict[str, list[tuple[float, float]]] = {}
    prov_by_id: dict[str, str] = {}
    for feat in fc["features"]:
        p = feat["properties"]
        if p.get("AnalysisStatus") != "Valid":
            continue
        rc = (p.get("RoadClass") or "").lower()
        if rc not in OVERTURE_CLASS_MAP:
            continue
        if p.get("SpeedLimit") is None or p.get("MedianSpeed") is None:
            continue
        sid = str(p["OBJECTID"])
        land = p.get("LandUse")
        rows.append(
            {
                "segment_id": sid,
                "posted_limit_kmh": float(p["SpeedLimit"]),
                "mean_speed_kmh": float(p["MedianSpeed"]),
                "p85_speed_kmh": float(p["F85thPercentileSpeed"]),
                "traffic_intensity": float(p.get("WeightedSample") or 0.0),
                "functional_class": OVERTURE_CLASS_MAP[rc],
                "is_urban": (land == "URBAN"),
                "intersection_density_per_km": np.nan,
                "length_m": float(p.get("Shape_Length") or 0.0),
                "school_proximity_m": np.nan,
                "market_proximity_m": np.nan,
                "population_density_per_km2": np.nan,
                "p2w_share": np.nan,
            }
        )
        prov_by_id[sid] = p.get("ProvinceID")
        coords = feat["geometry"]["coordinates"]  # LineString [lon,lat]
        geometry[sid] = [(lat, lon) for lon, lat in coords]
    df = pd.DataFrame(rows)
    # drop physically impossible rows up front (keeps validate_segments happy)
    df = df[(df.p85_speed_kmh >= df.mean_speed_kmh) & (df.mean_speed_kmh >= 0)]
    df = df.reset_index(drop=True)
    geometry = {sid: geometry[sid] for sid in df.segment_id}
    p2w_per_seg = {sid: p2w.get(prov_by_id.get(sid), p2w["__national__"]) for sid in df.segment_id}
    return df, geometry, p2w_per_seg


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    df, geometry, p2w_per_seg = build_frame()
    scored = score_segments(df)  # real misalignment + speeding; exposure ~0

    # recommendation-A exposure overlay
    ped = scored.is_urban.astype(float)  # urban presence proxy for ped/cyclists
    p2w_vuln = scored.segment_id.map(p2w_per_seg).astype(float)
    exposure_a = (W_PED_PRESENCE * ped + W_P2W_VULN * p2w_vuln).clip(0, 1)
    scored["vru_exposure_a"] = exposure_a
    scored["score_exposure_a"] = 100.0 * SCORE_WEIGHT_EXPOSURE * exposure_a
    scored["speed_safety_score_a"] = (
        scored.score_misalignment + scored.score_exposure_a + scored.score_speeding
    ).clip(0, 100)
    scored["risk_flag_a"] = (scored.limit_excess_kmh > 0) & (exposure_a >= EXPOSURE_FLAG_THRESHOLD)
    scored["score_band_a"] = score_band(scored.speed_safety_score_a)

    # ---- write real artifacts (gitignored outputs/) ----
    # overwrite the standard score columns in place with the A-overlay values
    map_df = scored.copy()
    map_df["score_exposure"] = scored["score_exposure_a"]
    map_df["vru_exposure"] = scored["vru_exposure_a"]
    map_df["risk_flag"] = scored["risk_flag_a"]
    map_df["speed_safety_score"] = scored["speed_safety_score_a"]
    fmap = build_priority_map(map_df, geometry, zoom_start=7)
    map_path = OUT / "thailand_nda_map.html"
    fmap.save(str(map_path))
    gj = export_geojson(map_df, geometry)
    gj_path = OUT / "thailand_nda.geojson"
    with open(gj_path, "w") as fh:
        json.dump(gj, fh)

    # ---- aggregate summary only (NDA-safe to print) ----
    n = len(scored)
    print(f"[scored sections] {n}")
    print("[score band distribution]")
    print(scored.score_band_a.value_counts().reindex(["low", "moderate", "high", "critical"]).fillna(0).astype(int).to_string())
    print(f"[risk-flagged] {int(scored.risk_flag_a.sum())} ({100*scored.risk_flag_a.mean():.1f}%)")
    print("[by functional_class]")
    print(scored.groupby("functional_class").size().to_string())
    print("[street_context split]")
    print(scored.street_context.value_counts().to_string())
    print(f"[urban share] {100*scored.is_urban.mean():.1f}%")
    q = scored.speed_safety_score_a.quantile([0.5, 0.75, 0.9, 0.99]).round(1)
    print(f"[score percentiles p50/p75/p90/p99] {q.tolist()}")
    print(f"[limit_excess>0 share] {100*(scored.limit_excess_kmh>0).mean():.1f}%")
    print(f"[operating_gap>0 (drivers over limit) share] {100*(scored.operating_gap_kmh>0).mean():.1f}%")
    print(f"[artifacts] {map_path.name}, {gj_path.name} -> {OUT}")


if __name__ == "__main__":
    main()
