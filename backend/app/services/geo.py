"""Geospatial helpers.

`haversine_meters` computes great-circle distance between two lat/lng points in metres.
The mobile client runs the same formula to gate check-in; the server re-runs it on sync as
defense in depth (the client could be tampered with).
"""
import math

EARTH_RADIUS_M = 6_371_000.0  # mean Earth radius in metres


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two WGS-84 coordinates, in metres."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return EARTH_RADIUS_M * c
