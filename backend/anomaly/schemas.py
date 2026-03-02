from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


class TelemetryEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = Field(default_factory=utc_now_iso)

    shipment_id: str
    device_id: str
    route_id: str
    route_name: str
    source_city: str
    destination_city: str
    source_latitude: float
    source_longitude: float
    destination_latitude: float
    destination_longitude: float
    transport_mode: Literal["SEA", "ROAD", "TRAIN"]

    latitude: float
    longitude: float
    speed_kmh: float
    heading_deg: float

    temperature_c: float
    humidity_pct: float
    pressure_kpa: float

    vibration_g: float
    shock_g: float
    door_open: bool

    battery_pct: float
    fuel_level_pct: float
    light_lux: float
    co2_ppm: float

    eta_minutes: int
    progress_pct: float = Field(ge=0, le=100)

    anomaly_score: float = Field(ge=0.0, le=100.0)
    severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    anomaly_tags: list[str] = Field(default_factory=list)
    payload_hash: str | None = None
    chain_tx_id: str | None = None
    chain_mode: str | None = None
    chain_logged_at: str | None = None
    asset_id: int | None = None
    asset_tx_id: str | None = None
    explorer_tx_url: str | None = None
    explorer_asset_url: str | None = None


class IngestResponse(BaseModel):
    accepted: bool
    event_id: str
    severity: str
    anomaly_score: float
    anomaly_tags: list[str]
    db_row_id: int | None = None
    payload_hash: str | None = None
    chain_tx_id: str | None = None
    chain_mode: str | None = None
    asset_id: int | None = None
    explorer_tx_url: str | None = None
    explorer_asset_url: str | None = None


class VerifyResponse(BaseModel):
    alert_id: str
    status: Literal["VERIFIED", "TAMPERED", "UNAVAILABLE"]
    on_chain_hash: str | None = None
    recomputed_hash: str
    tx_id: str | None = None
    asset_id: int | None = None
    chain_mode: str | None = None
    explorer_tx_url: str | None = None
    explorer_asset_url: str | None = None
    certificate_status: Literal["VERIFIED", "TAMPERED", "UNAVAILABLE"] | None = None
    certificate_reason: str | None = None
