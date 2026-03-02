from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any
import warnings

import joblib
import numpy as np


class TrainedAnomalyDetector:
    def __init__(self, artifacts_dir: str | None = None) -> None:
        base = Path(__file__).resolve().parent
        self.artifacts_dir = Path(artifacts_dir) if artifacts_dir else (base / "model_artifacts")
        self.enabled = False
        self.error: str | None = None

        self.feature_cols: list[str] = []
        self.scaler: Any = None
        self.iso_forest: Any = None
        self.lof: Any = None
        self.pca_model: Any = None
        self.pca_threshold: float = 0.0
        self.label_encoders: dict[str, Any] = {}

        self._load()

    def _load(self) -> None:
        try:
            self.feature_cols = list(joblib.load(self.artifacts_dir / "feature_cols.pkl"))
            self.scaler = joblib.load(self.artifacts_dir / "scaler.pkl")
            self.iso_forest = joblib.load(self.artifacts_dir / "isolation_forest.pkl")
            self.lof = joblib.load(self.artifacts_dir / "lof.pkl")
            self.pca_model = joblib.load(self.artifacts_dir / "pca_model.pkl")
            self.pca_threshold = float(np.load(self.artifacts_dir / "pca_threshold.npy"))
            self.label_encoders = dict(joblib.load(self.artifacts_dir / "label_encoders.pkl"))
            self.enabled = True
        except Exception as exc:
            self.enabled = False
            self.error = str(exc)

    @staticmethod
    def _safe_number(value: Any, default: float = 0.0) -> float:
        try:
            return float(value)
        except Exception:
            return default

    @staticmethod
    def _safe_bool(value: Any, default: bool = False) -> int:
        if isinstance(value, bool):
            return int(value)
        if value is None:
            return int(default)
        return int(str(value).lower() in {"1", "true", "yes"})

    def _infer_feature_map(self, event: dict[str, Any]) -> dict[str, float | str]:
        timestamp_raw = str(event.get("timestamp") or "")
        try:
            ts = datetime.fromisoformat(timestamp_raw.replace("Z", "+00:00"))
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=UTC)
        except Exception:
            ts = datetime.now(UTC)

        speed = self._safe_number(event.get("speed_kmh"))
        progress_pct = self._safe_number(event.get("progress_pct"))
        fuel_level_pct = self._safe_number(event.get("fuel_level_pct"), default=50.0)
        eta_minutes = self._safe_number(event.get("eta_minutes"), default=0.0)

        eta_variation_hours = max(0.0, (eta_minutes / 60.0) - max(0.0, 6.0 * (1.0 - progress_pct / 100.0)))
        traffic_congestion = float(np.clip((75.0 - speed) / 75.0, 0.0, 1.0))
        fuel_consumption_rate = max(0.1, speed * (1.0 + traffic_congestion) / 100.0)

        feature_map: dict[str, float | str] = {
            "vehicle_gps_latitude": self._safe_number(event.get("latitude")),
            "vehicle_gps_longitude": self._safe_number(event.get("longitude")),
            "vehicle_speed_kmh": speed,
            "temperature_c": self._safe_number(event.get("temperature_c")),
            "humidity_pct": self._safe_number(event.get("humidity_pct")),
            "pressure_kpa": self._safe_number(event.get("pressure_kpa")),
            "vibration_g": self._safe_number(event.get("vibration_g")),
            "shock_g": self._safe_number(event.get("shock_g")),
            "door_open": self._safe_bool(event.get("door_open")),
            "battery_pct": self._safe_number(event.get("battery_pct")),
            "fuel_level_pct": fuel_level_pct,
            "co2_ppm": self._safe_number(event.get("co2_ppm")),
            "light_lux": self._safe_number(event.get("light_lux")),
            "fuel_consumption_rate": fuel_consumption_rate,
            "eta_variation_hours": eta_variation_hours,
            "traffic_congestion_level": traffic_congestion,
            "warehouse_inventory_level": 55.0,
            "is_delayed": int(speed < 5.0 and progress_pct < 95.0),
            "fuel_anomaly_score": (fuel_consumption_rate - 0.7) / 0.4,
            "congestion_risk": traffic_congestion * eta_variation_hours,
            "inventory_stress": max(0.0, 60.0 - 55.0),
            "gps_movement": max(0.0, speed) / 120.0,
            "hour": ts.hour,
            "day_of_week": ts.weekday(),
            "month": ts.month,
            "is_weekend": int(ts.weekday() >= 5),
            "shipment_id": str(event.get("shipment_id") or "UNKNOWN"),
            "device_id": str(event.get("device_id") or "UNKNOWN"),
            "route_id": str(event.get("route_id") or "UNKNOWN"),
            "transport_mode": str(event.get("transport_mode") or "ROAD"),
            "source_city": str(event.get("source_city") or "UNKNOWN"),
            "destination_city": str(event.get("destination_city") or "UNKNOWN"),
            "severity": str(event.get("severity") or "LOW"),
        }

        return feature_map

    def _encode(self, col: str, value: float | str) -> float:
        if col in self.label_encoders:
            encoder = self.label_encoders[col]
            raw = str(value)
            classes = list(getattr(encoder, "classes_", []))
            if classes and raw not in classes:
                raw = classes[0]
            try:
                return float(encoder.transform([raw])[0])
            except Exception:
                return 0.0
        return self._safe_number(value)

    def score(self, event: dict[str, Any]) -> tuple[float, list[str]]:
        if not self.enabled:
            raise RuntimeError(self.error or "model_detector_not_enabled")

        feature_map = self._infer_feature_map(event)
        row = np.array([[self._encode(col, feature_map.get(col, 0.0)) for col in self.feature_cols]], dtype=float)
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message="X does not have valid feature names")
            scaled = self.scaler.transform(row)

            iso_score = float(self.iso_forest.decision_function(scaled)[0])
            iso_label = int(self.iso_forest.predict(scaled)[0])

            lof_score = float(self.lof.decision_function(scaled)[0])
            lof_label = int(self.lof.predict(scaled)[0])

        reduced = self.pca_model.transform(scaled)
        reconstructed = self.pca_model.inverse_transform(reduced)
        pca_error = float(np.mean((scaled - reconstructed) ** 2, axis=1)[0])
        pca_label = -1 if pca_error > self.pca_threshold else 1

        votes = int(iso_label == -1) + int(lof_label == -1) + int(pca_label == -1)
        score = min(100.0, round((votes / 3.0) * 60.0 + min(40.0, (pca_error / max(self.pca_threshold, 1e-9)) * 40.0), 2))

        tags: list[str] = []
        if iso_label == -1:
            tags.append("MODEL_ISO_ANOMALY")
        if lof_label == -1:
            tags.append("MODEL_LOF_ANOMALY")
        if pca_label == -1:
            tags.append("MODEL_PCA_ANOMALY")
        if votes >= 2:
            tags.append("MODEL_ENSEMBLE_ANOMALY")

        if iso_score < -0.1:
            tags.append("MODEL_ISO_LOW_MARGIN")
        if lof_score < -0.1:
            tags.append("MODEL_LOF_LOW_MARGIN")

        return score, sorted(set(tags))