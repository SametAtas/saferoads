# saferoads

Per-segment road risk scores for pedestrians, motorcyclists, and cyclists, built for the ADB AI for Safer Roads 2026 challenge.

![Bangkok road segments coloured by vulnerable-road-user risk](outputs/bangkok-risk-map.png)

Interactive map: [sametatas.github.io/saferoads](https://sametatas.github.io/saferoads/)

Each Bangkok segment has a 0-100 score for pedestrians, motorcyclists, and cyclists, plus an overall severity and a low, moderate, or high band. The score uses operating speed, survival curves, and how many of those users are present. A reader can see why a segment scored as it did.

## What is in this repository

1. Analytical model. Code in `src/saferoads/`, tests in `tests/`, notes in `docs/METHODOLOGY.md`.
2. Bangkok scores. 989 segments in `data/bangkok-vru-risk.public.json`.
3. Maps. Static Bangkok risk map (`outputs/bangkok-risk-map.png`). Interactive Thailand priority worklist (`outputs/priority-risk-map.html`), published on GitHub Pages.

## How the score works

The published Bangkok scores are built in four steps.

1. **Speed.** Use the operating speed of each segment (the 85th-percentile speed traffic travels).
2. **Survival.** Convert speed into a danger score from the impact survival figures in ADB RETA 5620: a struck pedestrian survives about 95 percent of the time at 32 km/h, about 55 percent at 48 km/h, and about 15 percent at 65 km/h. Motorcyclists and cyclists use separate curves.
3. **Exposure.** Weight that danger by how many vulnerable users are present, from street imagery and population. A fast road with nobody visible still keeps a floor of the speed hazard.
4. **Band.** Assign low, moderate, or high from the overall severity score.

More detail is in [docs/METHODOLOGY.md](docs/METHODOLOGY.md).

## Results (Bangkok)

989 road segments scored: 207 high, 286 moderate, 496 low.

## Data

This repository publishes derived outputs and code only. The raw operating-speed data provided under the challenge data agreement is not included. See [docs/DATA.md](docs/DATA.md).

## Reproducing

Python 3.10 or newer.

```bash
pip install -e .
pytest -q
python -c "from pathlib import Path; from saferoads.demo import run_demo; run_demo(Path('outputs'))"
```

The demo runs on synthetic segments and needs no external data. It writes an interactive map and a GeoJSON layer to `outputs/`.

## Structure

```text
src/saferoads/     scoring engine
tests/             test suite
docs/              methodology, data statement, guideline notes
data/              redacted per-segment scores (no raw speeds)
outputs/           interactive and static risk maps
notebooks/         analysis scripts for the real-data run
```

## License

MIT. See [LICENSE](LICENSE).
