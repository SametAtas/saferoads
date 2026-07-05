from __future__ import annotations

import pandas as pd

# Exposure-weighting for VRU danger.
#
# Speed gives the HAZARD (how lethal a crash is). Exposure gives how many
# vulnerable users are actually present. Real risk is hazard x exposure, but for
# a *warning* app we never under-state a fast road, so we use rule B: exposure
# scales the hazard only between EXPOSURE_FLOOR and 1.0. A fast road with no
# visible people still warns at FLOOR x hazard; a fast road full of pedestrians
# or motorbikes warns at full hazard.
#
# Exposure is multi-source (per ADB's guidance to combine open data):
#   - ambient population density (WorldPop), and
#   - measured VRU counts from street imagery (Mapillary + YOLO).

EXPOSURE_FLOOR: float = 0.6          # min share of hazard kept when exposure is 0
POP_CAP_PER_KM2: float = 15000.0     # population density saturating the ambient term
PED_COUNT_CAP: float = 2.0           # mean pedestrians/image saturating pedestrian exposure
P2W_COUNT_CAP: float = 1.5           # mean motorbikes/image saturating P2W exposure (rarer)
CYC_COUNT_CAP: float = 1.0           # mean cyclists/image saturating cyclist exposure (rare)


def population_exposure(pop_per_km2: pd.Series) -> pd.Series:
    """Ambient exposure (0-1) from population density; NaN -> 0."""
    return (pd.to_numeric(pop_per_km2, errors="coerce") / POP_CAP_PER_KM2).clip(0.0, 1.0).fillna(0.0)


def vision_exposure(count: pd.Series, cap: float) -> pd.Series:
    """Measured exposure (0-1) from a VRU count saturating at `cap`; NaN -> 0."""
    return (pd.to_numeric(count, errors="coerce") / cap).clip(0.0, 1.0).fillna(0.0)


def combined_exposure(population: pd.Series, vision: pd.Series) -> pd.Series:
    """Presence from either signal: vision (direct) or population (ambient base)."""
    return pd.concat([population, vision], axis=1).max(axis=1).clip(0.0, 1.0)


def apply_exposure(
    hazard: pd.Series,
    exposure: pd.Series,
    floor: float = EXPOSURE_FLOOR,
) -> pd.Series:
    """Rule B: scale a 0-100 speed hazard by exposure within [floor, 1.0]."""
    h = pd.to_numeric(hazard, errors="coerce")
    e = pd.to_numeric(exposure, errors="coerce").clip(0.0, 1.0)
    return (h * (floor + (1.0 - floor) * e)).clip(0.0, 100.0)
