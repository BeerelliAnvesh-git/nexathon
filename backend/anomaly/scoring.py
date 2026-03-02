from __future__ import annotations

import random
from typing import Any, Literal

from .model_detector import TrainedAnomalyDetector


class AnomalyScorer:
    def __init__(self, seed: int = 99) -> None:
        self.random = random.Random(seed)
        self.model_detector = TrainedAnomalyDetector()

    @staticmethod
    def severity(score: float) -> Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]:
        if score >= 85:
            return "CRITICAL"
        if score >= 65:
            return "HIGH"
        if score >= 35:
            return "MEDIUM"
        return "LOW"

    def score(self, event: dict[str, Any]) -> tuple[float, list[str]]:
        tags: list[str] = []
        score = 0.0

        if event["door_open"] and event["speed_kmh"] > 8:
            tags.append("DOOR_OPEN_IN_TRANSIT")
            score += 22
        if event["temperature_c"] > 9 and event["reefer_mode"]:
            tags.append("TEMP_SPIKE_COLD_CHAIN")
            score += 25
        if event["shock_g"] > 2.4:
            tags.append("SHOCK_SPIKE")
            score += 21
        if event["vibration_g"] > 1.2:
            tags.append("VIBRATION_HIGH")
            score += 12
        if event["battery_pct"] < 18:
            tags.append("LOW_BATTERY")
            score += 15
        if event["fuel_level_pct"] < 12:
            tags.append("LOW_FUEL")
            score += 14
        if event["speed_kmh"] < 3.5 and event["progress"] < 0.9:
            tags.append("POSSIBLE_DELAY")
            score += 10
        if event.get("gps_jump", False):
            tags.append("GPS_JUMP")
            score += 35
        if event["co2_ppm"] > 1500:
            tags.append("CO2_ELEVATED")
            score += 8

        score += self.random.uniform(0, 8)
        heuristic_score = min(100.0, round(score, 2))

        if not self.model_detector.enabled:
            return heuristic_score, tags

        try:
            model_score, model_tags = self.model_detector.score(event)
            combined_tags = sorted(set(tags + model_tags + ["MODEL_INFERENCE_ACTIVE"]))
            if "MODEL_ENSEMBLE_ANOMALY" in model_tags:
                model_weight = 0.25
            elif any(tag in model_tags for tag in {"MODEL_ISO_ANOMALY", "MODEL_LOF_ANOMALY", "MODEL_PCA_ANOMALY"}):
                model_weight = 0.08
            else:
                model_weight = 0.0

            heuristic_weight = 1.0 - model_weight
            combined_score = round((heuristic_score * heuristic_weight) + (model_score * model_weight), 2)
            return combined_score, combined_tags
        except Exception:
            fallback_tags = sorted(set(tags + ["MODEL_INFERENCE_FAILED"]))
            return heuristic_score, fallback_tags
