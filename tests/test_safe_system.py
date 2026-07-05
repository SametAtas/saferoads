from __future__ import annotations

from saferoads.safe_system import (
    CONTEXT_REFERENCE_KMH,
    HEAD_ON_SURVIVABLE_KMH,
    MARKET_ZONE_M,
    MOTORWAY_REFERENCE_KMH,
    PEDESTRIAN_ACTIVITY_DENSITY_PER_KM2,
    PEDESTRIAN_SURVIVABLE_KMH,
    SCHOOL_ZONE_M,
    SIDE_IMPACT_SURVIVABLE_KMH,
)


def test_pedestrian_survivable_kmh_value() -> None:
    assert PEDESTRIAN_SURVIVABLE_KMH == 30


def test_side_impact_survivable_kmh_value() -> None:
    assert SIDE_IMPACT_SURVIVABLE_KMH == 50


def test_head_on_survivable_kmh_value() -> None:
    assert HEAD_ON_SURVIVABLE_KMH == 70


def test_threshold_ordering_is_strictly_increasing() -> None:
    # Pedestrian threshold is the most protective; head-on the least.
    assert PEDESTRIAN_SURVIVABLE_KMH < SIDE_IMPACT_SURVIVABLE_KMH < HEAD_ON_SURVIVABLE_KMH


def test_motorway_reference_kmh_value() -> None:
    assert MOTORWAY_REFERENCE_KMH == 100


def test_school_zone_m_value() -> None:
    assert SCHOOL_ZONE_M == 200


def test_market_zone_m_value() -> None:
    assert MARKET_ZONE_M == 150


def test_pedestrian_activity_density_per_km2_value() -> None:
    assert PEDESTRIAN_ACTIVITY_DENSITY_PER_KM2 == 5000


def test_context_reference_kmh_maps_to_survivable_constants() -> None:
    assert CONTEXT_REFERENCE_KMH["pedestrian_priority"] == PEDESTRIAN_SURVIVABLE_KMH
    assert CONTEXT_REFERENCE_KMH["mixed_urban"] == SIDE_IMPACT_SURVIVABLE_KMH
    assert CONTEXT_REFERENCE_KMH["rural_undivided"] == HEAD_ON_SURVIVABLE_KMH
    assert CONTEXT_REFERENCE_KMH["motorway"] == MOTORWAY_REFERENCE_KMH


def test_context_reference_kmh_ordering_is_strictly_increasing() -> None:
    # More protective contexts must map to lower reference speeds.
    assert (
        CONTEXT_REFERENCE_KMH["pedestrian_priority"]
        < CONTEXT_REFERENCE_KMH["mixed_urban"]
        < CONTEXT_REFERENCE_KMH["rural_undivided"]
        < CONTEXT_REFERENCE_KMH["motorway"]
    )
