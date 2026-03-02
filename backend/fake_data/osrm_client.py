from __future__ import annotations

import json
from pathlib import Path

import polyline
import requests
from geopy.geocoders import Nominatim

from .routes import Coordinate


class OSRMClient:
    def __init__(self, cache_path: str = "route_cache.json") -> None:
        self.cache_path = Path(cache_path)
        self._cache = self._load_cache()

    def _load_cache(self) -> dict[str, list[Coordinate]]:
        if not self.cache_path.exists():
            return {}
        try:
            data = json.loads(self.cache_path.read_text(encoding="utf-8"))
            return {
                key: [(float(point[0]), float(point[1])) for point in points]
                for key, points in data.items()
                if isinstance(points, list)
            }
        except Exception:
            return {}

    def _persist_cache(self) -> None:
        serializable = {
            key: [[float(point[0]), float(point[1])] for point in points]
            for key, points in self._cache.items()
        }
        self.cache_path.write_text(json.dumps(serializable), encoding="utf-8")

    @staticmethod
    def geocode_city(city_name: str) -> Coordinate:
        geolocator = Nominatim(user_agent="supply_chain_oracle")
        location = geolocator.geocode(city_name)
        if not location:
            raise ValueError(f"Could not find coordinates for {city_name}")
        return (location.latitude, location.longitude)

    def get_real_route(self, start_coord: Coordinate, end_coord: Coordinate, cache_key: str) -> list[Coordinate]:
        if cache_key in self._cache:
            return self._cache[cache_key]

        lon1, lat1 = start_coord[1], start_coord[0]
        lon2, lat2 = end_coord[1], end_coord[0]
        url = (
            "https://router.project-osrm.org/route/v1/driving/"
            f"{lon1},{lat1};{lon2},{lat2}?overview=full&geometries=polyline"
        )

        response = requests.get(url, timeout=15)
        response.raise_for_status()
        payload = response.json()

        if payload.get("code") != "Ok":
            raise RuntimeError(f"OSRM routing failed: {payload}")

        encoded_polyline = payload["routes"][0]["geometry"]
        decoded = polyline.decode(encoded_polyline)
        if len(decoded) < 2:
            raise RuntimeError("OSRM returned insufficient route geometry")

        route = [(float(lat), float(lon)) for lat, lon in decoded]
        self._cache[cache_key] = route
        self._persist_cache()
        return route
