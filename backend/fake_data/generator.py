from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from anomaly import AnomalyScorer, TelemetryEvent

from .osrm_client import OSRMClient
from .routes import INDIA_ROUTE_SPECS, Coordinate, RouteSpec, heading_deg, haversine_km


@dataclass
class ShipmentState:
    shipment_id: str
    device_id: str
    route: RouteSpec
    path_points: list[Coordinate]
    cursor: int
    reefer_mode: bool
    battery_pct: float
    fuel_level_pct: float
    base_temp_c: float
    humidity_base_pct: float


class TelemetryGenerator:
    def __init__(self) -> None:
        self.random = random.Random(42)
        self.scorer = AnomalyScorer(seed=101)
        self.osrm = OSRMClient(cache_path=str(Path(__file__).with_name("route_cache.json")))
        self.states = self._init_shipments()
        self.shipment_ids = list(self.states.keys())
        self._rr_index = 0

    @staticmethod
    def _downsample(points: list[Coordinate], max_points: int = 160) -> list[Coordinate]:
        if len(points) <= max_points:
            return points
        step = max(1, len(points) // max_points)
        sampled = points[::step]
        if sampled[-1] != points[-1]:
            sampled.append(points[-1])
        return sampled

    @staticmethod
    def _fallback_line(start: Coordinate, end: Coordinate, points: int = 120) -> list[Coordinate]:
        return [
            (
                start[0] + (end[0] - start[0]) * (index / max(1, points - 1)),
                start[1] + (end[1] - start[1]) * (index / max(1, points - 1)),
            )
            for index in range(points)
        ]

    def _build_path(self, route: RouteSpec) -> list[Coordinate]:
        cache_key = f"{route.route_id}:{route.source_coord[0]},{route.source_coord[1]}->{route.destination_coord[0]},{route.destination_coord[1]}"
        try:
            full_path = self.osrm.get_real_route(route.source_coord, route.destination_coord, cache_key=cache_key)
            return self._downsample(full_path, max_points=180)
        except Exception:
            return self._fallback_line(route.source_coord, route.destination_coord, points=120)

    def _init_shipments(self) -> dict[str, ShipmentState]:
        states: dict[str, ShipmentState] = {}
        for index, route in enumerate(INDIA_ROUTE_SPECS, start=1):
            shipment_id = f"SHIP-{index:03d}"
            reefer_mode = index % 2 == 0
            path_points = self._build_path(route)
            states[shipment_id] = ShipmentState(
                shipment_id=shipment_id,
                device_id=f"DEV-{index:03d}",
                route=route,
                path_points=path_points,
                cursor=0,
                reefer_mode=reefer_mode,
                battery_pct=self.random.uniform(70.0, 98.0),
                fuel_level_pct=self.random.uniform(55.0, 96.0),
                base_temp_c=self.random.uniform(2.5, 6.0) if reefer_mode else self.random.uniform(18.0, 30.0),
                humidity_base_pct=self.random.uniform(42.0, 72.0),
            )
        return states

    def available_shipments(self) -> list[str]:
        return self.shipment_ids

    def stats(self) -> dict[str, int | str]:
        cache_file = str(Path(__file__).with_name("route_cache.json"))
        return {
            "dataset_path": "osrm-india-routes",
            "routes": len(INDIA_ROUTE_SPECS),
            "shipments": len(self.shipment_ids),
            "route_cache": cache_file,
        }

    @staticmethod
    def _clamp(value: float, low: float, high: float) -> float:
        return max(low, min(high, value))

    def _next_state(self, shipment_id: str | None) -> ShipmentState:
        if shipment_id is None:
            shipment_id = self.shipment_ids[self._rr_index % len(self.shipment_ids)]
            self._rr_index += 1
        if shipment_id not in self.states:
            shipment_id = self.shipment_ids[0]
        return self.states[shipment_id]

    def _mode_speed(self, mode: str, avg_speed_kmh: float) -> float:
        if mode == "TRAIN":
            return self._clamp(self.random.gauss(avg_speed_kmh, 8), 40.0, 100.0)
        return self._clamp(self.random.gauss(avg_speed_kmh, 10), 25.0, 95.0)

    def generate_event(self, shipment_id: str | None = None, force_anomaly: bool = False) -> TelemetryEvent:
        state = self._next_state(shipment_id)
        points = state.path_points
        idx = state.cursor % len(points)
        prev_idx = max(0, idx - 1)
        next_idx = min(len(points) - 1, idx + 1)

        current = points[idx]
        previous = points[prev_idx]
        nxt = points[next_idx]

        heading = heading_deg(previous, nxt)
        step_km = haversine_km(previous, current)
        speed_kmh = self._mode_speed(state.route.transport_mode, state.route.avg_speed_kmh)
        if step_km > 0:
            speed_kmh = self._clamp((speed_kmh * 0.65) + ((step_km / (2.5 / 60)) * 0.35), 20.0, 100.0)

        progress = idx / max(1, len(points) - 1)

        temperature_c = state.base_temp_c + self.random.uniform(-1.5, 1.5)
        humidity_pct = state.humidity_base_pct + self.random.uniform(-10.0, 10.0)
        pressure_kpa = 101.2 + self.random.uniform(-1.8, 1.8)

        vibration_g = self._clamp(self.random.gauss(0.55 if state.route.transport_mode == "ROAD" else 0.4, 0.25), 0.05, 2.1)
        shock_g = self._clamp(self.random.gauss(0.42 if state.route.transport_mode == "ROAD" else 0.28, 0.22), 0.04, 3.0)
        door_open = self.random.random() < (0.018 if state.route.transport_mode == "ROAD" else 0.008)

        state.battery_pct = max(2.0, state.battery_pct - self.random.uniform(0.05, 0.22))
        state.fuel_level_pct = max(1.0, state.fuel_level_pct - self.random.uniform(0.08, 0.35))

        light_lux = self.random.uniform(10, 180) if not door_open else self.random.uniform(1600, 5200)
        co2_ppm = self._clamp(self.random.gauss(780, 220), 380, 1900)
        gps_jump = False

        if force_anomaly or self.random.random() < 0.06:
            anomaly_kind = self.random.choice(["temp", "shock", "door", "delay", "battery"])
            if anomaly_kind == "temp":
                temperature_c += self.random.uniform(5.5, 10.0)
            elif anomaly_kind == "shock":
                shock_g += self.random.uniform(1.8, 3.6)
                vibration_g += self.random.uniform(0.6, 1.1)
            elif anomaly_kind == "door":
                door_open = True
                light_lux = self.random.uniform(2400, 6800)
            elif anomaly_kind == "delay":
                speed_kmh = self.random.uniform(0.4, 5.0)
            elif anomaly_kind == "battery":
                state.battery_pct = self.random.uniform(2.0, 12.0)
                state.fuel_level_pct = self.random.uniform(3.0, 15.0)

        if idx < len(points) - 1:
            remaining_distance = sum(
                haversine_km(points[i], points[i + 1])
                for i in range(idx, len(points) - 1)
            )
        else:
            remaining_distance = 0.0
        eta_minutes = int(max(5, (remaining_distance / max(speed_kmh, 5.0)) * 60))

        scoring_payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "shipment_id": state.shipment_id,
            "device_id": state.device_id,
            "route_id": state.route.route_id,
            "transport_mode": state.route.transport_mode,
            "source_city": state.route.source_city,
            "destination_city": state.route.destination_city,
            "latitude": current[0],
            "longitude": current[1],
            "progress": progress,
            "progress_pct": progress * 100,
            "eta_minutes": eta_minutes,
            "reefer_mode": state.reefer_mode,
            "speed_kmh": speed_kmh,
            "temperature_c": temperature_c,
            "humidity_pct": humidity_pct,
            "pressure_kpa": pressure_kpa,
            "vibration_g": vibration_g,
            "shock_g": shock_g,
            "door_open": door_open,
            "battery_pct": state.battery_pct,
            "fuel_level_pct": state.fuel_level_pct,
            "light_lux": light_lux,
            "co2_ppm": co2_ppm,
            "gps_jump": gps_jump,
            "severity": "LOW",
        }
        anomaly_score, anomaly_tags = self.scorer.score(scoring_payload)
        severity = self.scorer.severity(anomaly_score)

        state.cursor = (state.cursor + 1) % len(points)

        return TelemetryEvent(
            shipment_id=state.shipment_id,
            device_id=state.device_id,
            route_id=state.route.route_id,
            route_name=state.route.route_name,
            source_city=state.route.source_city,
            destination_city=state.route.destination_city,
            source_latitude=state.route.source_coord[0],
            source_longitude=state.route.source_coord[1],
            destination_latitude=state.route.destination_coord[0],
            destination_longitude=state.route.destination_coord[1],
            transport_mode=state.route.transport_mode,
            latitude=round(current[0], 6),
            longitude=round(current[1], 6),
            speed_kmh=round(speed_kmh, 2),
            heading_deg=round(heading, 2),
            temperature_c=round(temperature_c, 2),
            humidity_pct=round(humidity_pct, 2),
            pressure_kpa=round(pressure_kpa, 2),
            vibration_g=round(vibration_g, 3),
            shock_g=round(shock_g, 3),
            door_open=door_open,
            battery_pct=round(state.battery_pct, 2),
            fuel_level_pct=round(state.fuel_level_pct, 2),
            light_lux=round(light_lux, 2),
            co2_ppm=round(co2_ppm, 2),
            eta_minutes=eta_minutes,
            progress_pct=round(progress * 100, 2),
            anomaly_score=anomaly_score,
            severity=severity,
            anomaly_tags=anomaly_tags,
            timestamp=datetime.now(UTC).isoformat(),
        )
