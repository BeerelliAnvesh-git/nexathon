from __future__ import annotations

import hashlib
import json
from typing import Any

DYNAMIC_KEYS = {
    "event_id",
    "timestamp",
    "db_row_id",
    "payload_hash",
    "chain_tx_id",
    "chain_mode",
    "chain_logged_at",
    "asset_id",
    "asset_tx_id",
    "explorer_tx_url",
    "explorer_asset_url",
}


def _normalize(value: Any) -> Any:
    if isinstance(value, dict):
        normalized: dict[str, Any] = {}
        for key in sorted(value.keys()):
            if key in DYNAMIC_KEYS:
                continue
            normalized[key] = _normalize(value[key])
        return normalized

    if isinstance(value, list):
        return [_normalize(item) for item in value]

    if isinstance(value, float):
        return round(value, 6)

    return value


def canonical_payload(payload: dict[str, Any]) -> dict[str, Any]:
    return _normalize(payload)


def canonical_json(payload: dict[str, Any]) -> str:
    normalized = canonical_payload(payload)
    return json.dumps(normalized, separators=(",", ":"), sort_keys=True, ensure_ascii=False)


def payload_sha256(payload: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()
