from __future__ import annotations

# Safe System biomechanical speed thresholds (km/h).
# Source: WHO Safe System principles; ADB AI for Safer Roads challenge brief.
# Below each threshold the human body can typically survive the named crash type.

# A pedestrian struck at or below 30 km/h has roughly 90% survival probability.
PEDESTRIAN_SURVIVABLE_KMH: int = 30

# Vehicle occupant deaths rise sharply in side-impact collisions above 50 km/h;
# used as the urban reference limit for mixed-use environments.
SIDE_IMPACT_SURVIVABLE_KMH: int = 50

# Restrained vehicle occupants in a head-on collision survive reliably below 70 km/h;
# used as the rural arterial reference limit.
HEAD_ON_SURVIVABLE_KMH: int = 70

# Access-controlled, grade-separated roads with no at-grade pedestrian or cyclist
# conflicts; Safe System guidance permits higher reference speeds where separation
# is structurally assured. Provisional; recalibrated in Task 6.
MOTORWAY_REFERENCE_KMH: int = 100

# Proximity thresholds for pedestrian-priority context classification.
# Source: ADB Road Safety Guidelines (RETA 5620); values are provisional,
# recalibrated against local data in Task 6.

# School within this distance places the segment in pedestrian-priority context.
# Represents typical school-zone taper extent; ADB guidelines p. 4.10-8.
SCHOOL_ZONE_M: int = 200

# Market within this distance implies heavy roadside pedestrian activity.
# ADB guidelines p. 4.4-6 (roadside selling and lay-by guidance). Provisional.
MARKET_ZONE_M: int = 150

# Urban segments at or above this population density are treated as
# pedestrian-priority; proxy for pedestrian activity when land-use data are absent.
# Provisional; recalibrated in Task 6 against observed activity data.
PEDESTRIAN_ACTIVITY_DENSITY_PER_KM2: int = 5000

# Maps each street context to its Safe System reference speed (km/h).
# Keys must match CONTEXTS in safe_speed.py; values reference constants above
# so a single edit propagates everywhere.
CONTEXT_REFERENCE_KMH: dict[str, int] = {
    "pedestrian_priority": PEDESTRIAN_SURVIVABLE_KMH,
    "mixed_urban": SIDE_IMPACT_SURVIVABLE_KMH,
    "rural_undivided": HEAD_ON_SURVIVABLE_KMH,
    "motorway": MOTORWAY_REFERENCE_KMH,
}
