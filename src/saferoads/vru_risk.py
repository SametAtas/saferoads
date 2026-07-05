from __future__ import annotations

import numpy as np
import pandas as pd

# Vulnerable-road-user (VRU) danger from REAL measured operating speed.
#
# For pedestrians and powered-two-wheeler riders, the most reliable danger
# signal is how fast traffic actually moves (the 85th-percentile speed), not the
# posted limit (which the data guide flags as "not validated" and which is
# present on only ~25% of sections). We map that real speed to a fatality risk
# using ADB's own pedestrian survival figures (Road Safety Guidelines for the
# Asian and Pacific Region, RETA 5620, p. 4.5-6: ~95% survival up to 32 km/h,
# ~55% by 48 km/h, ~15% by 65 km/h). Riders carry slightly more protection at
# low speed but are highly exposed at speed, so they use a separate curve.

# Pedestrian: impact speed (km/h) -> fatality probability (1 - survival), ADB p.4.5-6.
_PED_SPEED = (20.0, 32.0, 48.0, 65.0, 80.0, 120.0)
_PED_FATALITY = (0.02, 0.05, 0.45, 0.85, 0.95, 0.99)

# Powered two-wheeler: rider fatality vs the speed of surrounding traffic. Anchored
# to Safe System occupant thresholds (side-impact ~50, head-on ~70 km/h).
_P2W_SPEED = (30.0, 50.0, 70.0, 90.0, 120.0)
_P2W_FATALITY = (0.05, 0.35, 0.75, 0.92, 0.98)

# Cyclist: an unprotected user like a pedestrian (Safe System groups both in the
# ~30 km/h survivable category) with marginally more tolerance; curve sits just
# below the pedestrian one.
_CYC_SPEED = (25.0, 40.0, 55.0, 70.0, 90.0, 120.0)
_CYC_FATALITY = (0.04, 0.30, 0.70, 0.88, 0.95, 0.99)

# Danger bands (match the app's existing low/moderate/high scheme).
_MODERATE = 30.0
_HIGH = 60.0


def _risk(f85: pd.Series, speed: tuple[float, ...], fatality: tuple[float, ...]) -> pd.Series:
    """Interpolate a 0-100 fatality-based danger from measured 85th-pct speed."""
    s = pd.to_numeric(f85, errors="coerce")
    out = np.interp(s.to_numpy(dtype=float), speed, fatality) * 100.0
    return pd.Series(out, index=s.index).clip(0.0, 100.0)


def pedestrian_risk(f85: pd.Series) -> pd.Series:
    """Pedestrian danger (0-100) from real operating speed (ADB survival curve)."""
    return _risk(f85, _PED_SPEED, _PED_FATALITY)


def twowheeler_risk(f85: pd.Series) -> pd.Series:
    """Powered-two-wheeler rider danger (0-100) from real operating speed."""
    return _risk(f85, _P2W_SPEED, _P2W_FATALITY)


def cyclist_risk(f85: pd.Series) -> pd.Series:
    """Cyclist danger (0-100) from real operating speed (unprotected VRU)."""
    return _risk(f85, _CYC_SPEED, _CYC_FATALITY)


def vru_band(score: pd.Series) -> pd.Series:
    """Map a 0-100 danger score to low / moderate / high."""
    s = pd.to_numeric(score, errors="coerce")
    return pd.Series(
        np.where(s >= _HIGH, "high", np.where(s >= _MODERATE, "moderate", "low")),
        index=s.index,
    )
