from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal


Coordinate = tuple[float, float]
TransportMode = Literal["ROAD", "TRAIN"]


@dataclass(frozen=True)
class RouteSpec:
    route_id: str
    route_name: str
    source_city: str
    destination_city: str
    source_coord: Coordinate
    destination_coord: Coordinate
    transport_mode: TransportMode
    avg_speed_kmh: float


INDIA_ROUTE_SPECS: list[RouteSpec] = [
    RouteSpec(
        route_id="IND-ROAD-001",
        route_name="Hyderabad to Bengaluru",
        source_city="Hyderabad",
        destination_city="Bengaluru",
        source_coord=(17.3850, 78.4867),
        destination_coord=(12.9716, 77.5946),
        transport_mode="ROAD",
        avg_speed_kmh=56,
    ),
    RouteSpec(
        route_id="IND-ROAD-002",
        route_name="Delhi to Jaipur",
        source_city="Delhi",
        destination_city="Jaipur",
        source_coord=(28.6139, 77.2090),
        destination_coord=(26.9124, 75.7873),
        transport_mode="ROAD",
        avg_speed_kmh=58,
    ),
    RouteSpec(
        route_id="IND-ROAD-003",
        route_name="Mumbai to Pune",
        source_city="Mumbai",
        destination_city="Pune",
        source_coord=(19.0760, 72.8777),
        destination_coord=(18.5204, 73.8567),
        transport_mode="ROAD",
        avg_speed_kmh=52,
    ),
    RouteSpec(
        route_id="IND-TRAIN-001",
        route_name="Delhi to Kanpur Freight Rail",
        source_city="Delhi",
        destination_city="Kanpur",
        source_coord=(28.6139, 77.2090),
        destination_coord=(26.4499, 80.3319),
        transport_mode="TRAIN",
        avg_speed_kmh=74,
    ),
    RouteSpec(
        route_id="IND-TRAIN-002",
        route_name="Mumbai to Surat Freight Rail",
        source_city="Mumbai",
        destination_city="Surat",
        source_coord=(19.0760, 72.8777),
        destination_coord=(21.1702, 72.8311),
        transport_mode="TRAIN",
        avg_speed_kmh=70,
    ),
    RouteSpec(
        route_id="IND-TRAIN-003",
        route_name="Chennai to Bengaluru Freight Rail",
        source_city="Chennai",
        destination_city="Bengaluru",
        source_coord=(13.0827, 80.2707),
        destination_coord=(12.9716, 77.5946),
        transport_mode="TRAIN",
        avg_speed_kmh=72,
    ),
]


def haversine_km(start: Coordinate, end: Coordinate) -> float:
    lat1, lon1 = map(math.radians, start)
    lat2, lon2 = map(math.radians, end)
    d_lat = lat2 - lat1
    d_lon = lon2 - lon1
    a = math.sin(d_lat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(d_lon / 2) ** 2
    return 6371.0 * (2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)))


def heading_deg(start: Coordinate, end: Coordinate) -> float:
    lat1 = math.radians(start[0])
    lon1 = math.radians(start[1])
    lat2 = math.radians(end[0])
    lon2 = math.radians(end[1])
    d_lon = lon2 - lon1
    x = math.sin(d_lon) * math.cos(lat2)
    y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(d_lon)
    return (math.degrees(math.atan2(x, y)) + 360) % 360
