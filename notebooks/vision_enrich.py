"""Vision-in-the-loop enrichment: fetch Google Street View imagery for the
flagged worklist so a vision model can supply the road context the NDA data
lacks (median/barrier -> arterial vs expressway, VRU presence, roadside
activity). Acquisition spike (network); NOT a unit-tested deliverable module.

Security: the API key is read ONLY from the GOOGLE_MAPS_API_KEY environment
variable. It is never hardcoded, printed, or written to disk. Images cache to
outputs/ (gitignored); no NDA rows are committed.

Pipeline:
  outputs/streetview_manifest.csv (built upstream)  ->  per segment:
    1. metadata probe (FREE) - does Street View imagery exist here?
    2. if OK, fetch the static image to outputs/streetview_images/<id>.jpg
    3. record coverage status in outputs/streetview_fetch_log.csv
A vision model then classifies the cached images (separate step).
"""
from __future__ import annotations

import csv
import os
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "outputs"
MANIFEST = OUT / "streetview_manifest.csv"
IMAGE_DIR = OUT / "streetview_images"
FETCH_LOG = OUT / "streetview_fetch_log.csv"

META_URL = "https://maps.googleapis.com/maps/api/streetview/metadata"
IMAGE_URL = "https://maps.googleapis.com/maps/api/streetview"
IMAGE_SIZE = "640x640"
FOV = "80"
TIMEOUT = 15


def _require_key() -> str:
    """Return the Maps API key from the environment, or raise a clear error."""
    key = os.environ.get("GOOGLE_MAPS_API_KEY")
    if not key:
        raise RuntimeError(
            "GOOGLE_MAPS_API_KEY is not set. Export it (do not paste it into code) "
            "before running: export GOOGLE_MAPS_API_KEY=...your_key..."
        )
    return key


def load_manifest(limit: int | None = None) -> list[dict[str, str]]:
    """Read the flagged-segment manifest (segment_id, lat, lon, score, ...)."""
    with open(MANIFEST, newline="") as fh:
        rows = list(csv.DictReader(fh))
    return rows[:limit] if limit else rows


def _safe_get(url: str, params: dict[str, str], key: str, session: requests.Session) -> requests.Response:
    """GET that never leaks the key: any error message has the key redacted."""
    try:
        resp = session.get(url, params=params, timeout=TIMEOUT)
        resp.raise_for_status()
        return resp
    except requests.RequestException as exc:
        raise RuntimeError("request failed: " + str(exc).replace(key, "<KEY>")) from None


def metadata_status(lat: str, lon: str, key: str, session: requests.Session) -> str:
    """Return the Street View metadata status ('OK', 'ZERO_RESULTS', ...).

    This endpoint is free and is checked before any (billed) image fetch.
    """
    resp = _safe_get(META_URL, {"location": f"{lat},{lon}", "key": key}, key, session)
    return str(resp.json().get("status", "UNKNOWN"))


def fetch_image(lat: str, lon: str, key: str, out_path: Path, session: requests.Session) -> bool:
    """Fetch the static Street View image to out_path. Returns True on success."""
    resp = _safe_get(
        IMAGE_URL,
        {"size": IMAGE_SIZE, "location": f"{lat},{lon}", "fov": FOV, "key": key},
        key,
        session,
    )
    if not resp.headers.get("content-type", "").startswith("image"):
        return False
    out_path.write_bytes(resp.content)
    return True


def dry_run(limit: int = 3) -> None:
    """Validate the manifest and URL construction without any network call."""
    rows = load_manifest(limit)
    print(f"manifest rows: {len(load_manifest())} (showing {len(rows)} dry)")
    for r in rows:
        # key intentionally shown as <KEY>; never the real value
        meta = f"{META_URL}?location={r['lat']},{r['lon']}&key=<KEY>"
        print(f"  seg {r['segment_id']} score {r['score']} band {r['band']} -> {meta}")
    print("dry run OK (no network, no key used)")


def enrich(limit: int) -> None:
    """Coverage-probe and fetch images for the top `limit` flagged segments."""
    key = _require_key()
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    rows = load_manifest(limit)
    session = requests.Session()
    results: list[dict[str, str]] = []
    covered = fetched = 0
    for r in rows:
        img_path = IMAGE_DIR / f"{r['segment_id']}.jpg"
        ok = False
        if img_path.exists():
            # already paid for and saved - never re-fetch (protects quota/cost)
            results.append({
                "segment_id": r["segment_id"], "score": r["score"], "band": r["band"],
                "coverage": "CACHED", "image": str(img_path),
            })
            covered += 1
            fetched += 1
            continue
        try:
            status = metadata_status(r["lat"], r["lon"], key, session)
            if status == "OK":
                covered += 1
                ok = fetch_image(r["lat"], r["lon"], key, img_path, session)
                fetched += int(ok)
        except RuntimeError as exc:
            status = "ERROR"
            print(f"  seg {r['segment_id']}: {exc}")  # key already redacted
        results.append({
            "segment_id": r["segment_id"], "score": r["score"], "band": r["band"],
            "coverage": status, "image": str(img_path) if ok else "",
        })
    with open(FETCH_LOG, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["segment_id", "score", "band", "coverage", "image"])
        writer.writeheader()
        writer.writerows(results)
    print(f"probed {len(rows)} | imagery available {covered} | fetched {fetched}")
    print(f"log -> {FETCH_LOG} | images -> {IMAGE_DIR} (both gitignored)")


if __name__ == "__main__":
    import sys

    n = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    if len(sys.argv) > 1 and sys.argv[1] == "fetch":
        enrich(n)
    else:
        dry_run()
