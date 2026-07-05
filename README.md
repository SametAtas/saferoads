# saferoads

A transparent analytical model that scores every road segment by how dangerous
it is to vulnerable road users (pedestrians, motorcyclists, and cyclists), and
maps the result. Built for the ADB "AI for Safer Roads 2026" Innovation
Challenge.

Each segment receives a 0-100 Speed Safety Score and an action band (low,
moderate, high). The score is not a black-box prediction. It is an auditable
composition of named factors: how far the operating speed sits above the speed a
vulnerable road user could survive, and how many of those users are actually
present on the segment. A transport official can read exactly why any segment was
flagged.

## What is in this repository

This repository holds the three deliverables of the submission.

1. **Analytical model.** The scoring engine, its methodology, and its evaluation.
   Code in `src/saferoads/`, tests in `tests/`, methodology in
   `docs/METHODOLOGY.md`.
2. **Speed Safety Score.** A per-segment classification for Bangkok (989
   segments, banded high / moderate / low). See
   `data/bangkok-vru-risk.public.json`.
3. **Geospatial visualization.** An interactive map of the speed-unsafe
   segments (`outputs/priority-risk-map.html`) and a static Bangkok risk map
   (`outputs/bangkok-risk-map.png`).

## How the score works

The model runs in five stages, each adding named columns to a validated segment
table. Nothing is hidden.

1. **Speed.** Use the operating speed of each segment (the 85th-percentile speed
   real traffic travels).
2. **Survival.** Convert speed into a survival probability using the impact
   survival curves from ADB RETA 5620: a struck pedestrian survives about 95
   percent of the time at 32 km/h, about 55 percent at 48 km/h, and about 15
   percent at 65 km/h.
3. **Exposure.** Count the vulnerable users actually present, detected from
   street imagery, cross-checked against population. A rider detected as both a
   person and a motorcycle is counted once, as a rider, not as a pedestrian.
4. **Score.** For each user type, combine the survival-based risk with an
   exposure weight, floored so a genuinely fast road never scores as safe on an
   empty frame. Rank every segment and assign bands by percentile.
5. **Validation.** Review the top-ranked segments against their street imagery.
   About 57 percent of flagged high-risk segments are confirmed as genuine
   surface streets, and about 40 percent of false positives (divided
   expressways with no pedestrian access) are removed.

Full detail, evaluation, and results are in
[docs/METHODOLOGY.md](docs/METHODOLOGY.md).

## Results (Bangkok)

989 road segments scored and banded: 207 high, 286 moderate, 496 low. The output
is a prioritized worklist a road safety agency can act on, and the same scores
power a safer-route option in the consumer app.

## Data

This repository publishes derived outputs and code only. The raw operating-speed
data provided under the challenge data agreement is never included. See
[docs/DATA.md](docs/DATA.md) for the full data statement and source list.

## Reproducing

Python 3.10 or newer.

```bash
pip install -e .
pytest -q
python -c "from pathlib import Path; from saferoads.demo import run_demo; run_demo(Path('outputs'))"
```

The demo runs on synthetic archetypes and requires no external data. It writes an
interactive priority map and a GIS-ready GeoJSON feature layer to `outputs/`.

## Structure

```text
src/saferoads/     scoring engine (safe speed, exposure, risk, score, mapping)
tests/             full test suite
docs/              methodology, data statement, guideline notes
data/              redacted per-segment Speed Safety Score (no raw speeds)
outputs/           interactive and static risk maps
notebooks/         analysis scripts for the real-data run
```

## License

MIT. See [LICENSE](LICENSE).
