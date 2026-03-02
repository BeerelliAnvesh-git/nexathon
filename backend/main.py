from __future__ import annotations

import asyncio
import json
import logging
import re
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, cast

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv
from pydantic import BaseModel

from algorand import AlgorandService
from anomaly import IngestResponse, SQLiteTelemetryRepository, TelemetryEvent, VerifyResponse, canonical_payload, payload_sha256
from fake_data import TelemetryGenerator


load_dotenv(dotenv_path=Path(__file__).with_name(".env"), override=False)


generator = TelemetryGenerator()
repository = SQLiteTelemetryRepository(db_path="telemetry.db")
algorand_service = AlgorandService()
event_buffer: deque[TelemetryEvent] = deque(maxlen=5000)
force_next_critical_shipments: set[str] = set()
force_next_critical_global = False

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("telemetry")


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        yield
    finally:
        repository.clear_events()
        event_buffer.clear()
        logger.info("SHUTDOWN_CLEANUP | Cleared telemetry events from SQLite and memory buffer")


app = FastAPI(title="Supply Chain Telemetry Generator", version="0.2.0", lifespan=lifespan)


class ManualInjectRequest(BaseModel):
    shipment_id: str | None = None
    severity: str = "CRITICAL"
    sabotage: bool = False
    target_alert_id: str | None = None


class ForceCriticalNextRequest(BaseModel):
    shipment_id: str | None = None


def _log_event(action: str, event: TelemetryEvent, db_row_id: int | None = None) -> None:
    payload = event.model_dump()
    payload["db_row_id"] = db_row_id
    logger.info("%s | %s", action, json.dumps(payload, separators=(",", ":"), sort_keys=True))


def _store_event(source: str, event: TelemetryEvent) -> int:
    db_row_id = repository.save_event(event, source=source)
    _log_event(f"DB_STORE[{source}]", event, db_row_id=db_row_id)
    return db_row_id


def _process_chain(event: TelemetryEvent) -> TelemetryEvent:
    normalized = canonical_payload(event.model_dump())
    payload_hash = payload_sha256(normalized)
    event.payload_hash = payload_hash

    if event.severity not in {"HIGH", "CRITICAL"}:
        return event

    if event.severity == "CRITICAL":
        chain_result = algorand_service.log_critical_alert_atomic(event.event_id, payload_hash)
        if not chain_result.get("logged") or not chain_result.get("minted"):
            error = str(chain_result.get("error", "critical_atomic_group_failed"))
            raise RuntimeError(_format_chain_error(error))

        event.chain_mode = chain_result.get("chain_mode")
        event.chain_tx_id = chain_result.get("chain_tx_id")
        event.chain_logged_at = chain_result.get("chain_logged_at")
        event.explorer_tx_url = algorand_service.explorer_tx_url(event.chain_tx_id)
        event.asset_id = chain_result.get("asset_id")
        event.asset_tx_id = chain_result.get("asset_tx_id")
        event.explorer_asset_url = algorand_service.explorer_asset_url(event.asset_id)
        return event

    chain_result = algorand_service.log_alert(
        alert_id=event.event_id,
        severity=event.severity,
        payload_hash=payload_hash,
    )
    if not chain_result.get("logged"):
        error = str(chain_result.get("error", "high_alert_chain_log_failed"))
        raise RuntimeError(_format_chain_error(error))

    event.chain_mode = chain_result.get("chain_mode")
    event.chain_tx_id = chain_result.get("chain_tx_id")
    event.chain_logged_at = chain_result.get("chain_logged_at")
    event.explorer_tx_url = algorand_service.explorer_tx_url(event.chain_tx_id)

    return event


def _persist_processed_event(source: str, event: TelemetryEvent, tolerate_chain_errors: bool = False) -> int:
    try:
        processed = _process_chain(event)
    except Exception as exc:
        if not tolerate_chain_errors:
            raise

        tags = set(event.anomaly_tags)
        tags.add("chain_error")
        event.anomaly_tags = sorted(tags)
        event.chain_mode = "CHAIN_FAILED"
        event.chain_tx_id = None
        event.chain_logged_at = None
        event.explorer_tx_url = None
        event.asset_id = None
        event.asset_tx_id = None
        event.explorer_asset_url = None
        processed = event
        logger.error("CHAIN_PROCESS_FAILED[%s] | %s", source, str(exc))

    event_buffer.append(processed)
    _log_event(f"GENERATED[{source}]", processed)
    return _store_event(source, processed)


def _force_critical_event(event: TelemetryEvent) -> None:
    tags = set(event.anomaly_tags)
    tags.add("manual_force_critical")
    event.severity = cast(Any, "CRITICAL")
    event.anomaly_score = max(event.anomaly_score, 95.0)
    event.anomaly_tags = sorted(tags)


def _format_chain_error(error: str) -> str:
    match = re.search(r"balance\s+(\d+)\s+below\s+min\s+(\d+)\s+\((\d+)\s+assets\)", error)
    if not match:
        return error

    balance = int(match.group(1))
    min_required = int(match.group(2))
    assets = int(match.group(3))
    shortfall = max(min_required - balance, 0)

    return (
        "algorand_admin_insufficient_balance: "
        f"balance={balance} microAlgos, min_required={min_required} microAlgos, "
        f"shortfall={shortfall} microAlgos, assets={assets}. "
        "Fund the admin wallet or reduce held assets before on-chain log/certificate operations."
    )


def _is_sabotage_payload(payload: dict[str, Any]) -> bool:
    tags = payload.get("anomaly_tags")
    if not isinstance(tags, list):
        return False
    return any(isinstance(tag, str) and (tag == "sabotage" or tag.startswith("sabotage_target:")) for tag in tags)


def _is_chain_backed_alert(alert_id: str) -> bool:
    evidence = algorand_service.infer_alert_chain_evidence(alert_id)
    return bool(
        evidence.get("log_tx_id")
        or evidence.get("certificate_asset_id")
        or evidence.get("box_hash")
    )


def _generate_live_event(shipment_id: str | None, force_anomaly: bool = False) -> TelemetryEvent:
    global force_next_critical_global

    force_critical = False
    if shipment_id:
        force_critical = shipment_id in force_next_critical_shipments
        if force_critical:
            force_next_critical_shipments.discard(shipment_id)
    elif force_next_critical_global:
        force_critical = True
        force_next_critical_global = False

    event = generator.generate_event(shipment_id=shipment_id, force_anomaly=force_anomaly or force_critical)
    if force_critical:
        _force_critical_event(event)
    return event


@app.get("/health")
def health() -> dict[str, str]:
    algo_health = algorand_service.health()
    source_stats = generator.stats()
    response = {
        "status": "ok",
        "service": "telemetry-generator",
        "database": "sqlite",
        "db_file": "telemetry.db",
        "algorand_status": algo_health["status"],
        "algorand_mode": algo_health.get("mode", "disabled"),
        "algorand_network": algo_health.get("network", "testnet"),
        "dataset_path": str(source_stats["dataset_path"]),
        "available_routes": str(source_stats["routes"]),
        "transport_scope": "india-road-train",
    }
    if "error" in algo_health:
        response["algorand_error"] = str(algo_health["error"])
    return response


@app.get("/api/shipments", response_model=list[str])
def list_shipments() -> list[str]:
    return generator.available_shipments()


@app.get("/telemetry/sample", response_model=list[TelemetryEvent])
def telemetry_sample(
    count: int = Query(default=10, ge=1, le=500),
    force_anomaly: bool = Query(default=False),
) -> list[TelemetryEvent]:
    events = [generator.generate_event(force_anomaly=force_anomaly) for _ in range(count)]
    for event in events:
        _persist_processed_event("sample", event)
    return events


@app.post("/api/force-critical-next")
def force_critical_next(request: ForceCriticalNextRequest | None = None) -> dict[str, object]:
    global force_next_critical_global

    shipment_id = request.shipment_id.strip() if request and request.shipment_id else None
    if shipment_id:
        if shipment_id not in generator.available_shipments():
            raise HTTPException(status_code=404, detail="shipment_not_found")
        force_next_critical_shipments.add(shipment_id)
    else:
        force_next_critical_global = True

    return {
        "armed": True,
        "shipment_id": shipment_id,
        "message": "next_log_will_be_critical",
    }


@app.get("/api/{shipment_id}/", response_model=TelemetryEvent)
def shipment_stream_point(
    shipment_id: str,
    force_anomaly: bool = Query(default=False),
) -> TelemetryEvent:
    event = _generate_live_event(shipment_id=shipment_id, force_anomaly=force_anomaly)
    _persist_processed_event("api_shipment", event)
    return event


@app.get("/telemetry/stream")
async def telemetry_stream(interval_ms: int = Query(default=1000, ge=300, le=10000)) -> StreamingResponse:
    async def event_generator():
        while True:
            event = _generate_live_event(shipment_id=None)
            _persist_processed_event("sse", event, tolerate_chain_errors=True)
            payload = json.dumps(event.model_dump(), separators=(",", ":"), sort_keys=True)
            yield f"data: {payload}\n\n"
            await asyncio.sleep(interval_ms / 1000)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.post("/ingest/telemetry", response_model=IngestResponse)
def ingest_telemetry(event: TelemetryEvent) -> IngestResponse:
    _log_event("INGEST_RECEIVED[/ingest/telemetry]", event)
    db_row_id = _persist_processed_event("ingest", event)
    return IngestResponse(
        accepted=True,
        event_id=event.event_id,
        severity=event.severity,
        anomaly_score=event.anomaly_score,
        anomaly_tags=event.anomaly_tags,
        db_row_id=db_row_id,
        payload_hash=event.payload_hash,
        chain_tx_id=event.chain_tx_id,
        chain_mode=event.chain_mode,
        asset_id=event.asset_id,
        explorer_tx_url=event.explorer_tx_url,
        explorer_asset_url=event.explorer_asset_url,
    )


@app.post("/ingest/manual-anomaly", response_model=TelemetryEvent)
def manual_anomaly_inject(request: ManualInjectRequest) -> TelemetryEvent:
    severity = request.severity.upper()
    if severity == "NORMAL":
        severity = "LOW"
    valid_severities = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
    if severity not in valid_severities:
        raise HTTPException(status_code=400, detail="invalid_severity")

    event = generator.generate_event(shipment_id=request.shipment_id, force_anomaly=True)
    target_alert_id = request.target_alert_id.strip() if request.target_alert_id else None

    if target_alert_id:
        target_record = repository.get_event_record(target_alert_id)
        if target_record is None:
            raise HTTPException(status_code=404, detail="target_alert_not_found")

        target_payload = cast(dict[str, Any], target_record["payload"])
        chain_evidence = algorand_service.infer_alert_chain_evidence(target_alert_id)
        event.shipment_id = str(target_payload.get("shipment_id", event.shipment_id))
        event.route_id = str(target_payload.get("route_id", event.route_id))
        event.route_name = str(target_payload.get("route_name", event.route_name))
        event.source_city = str(target_payload.get("source_city", event.source_city))
        event.destination_city = str(target_payload.get("destination_city", event.destination_city))
        event.source_latitude = float(target_payload.get("source_latitude", event.source_latitude))
        event.source_longitude = float(target_payload.get("source_longitude", event.source_longitude))
        event.destination_latitude = float(target_payload.get("destination_latitude", event.destination_latitude))
        event.destination_longitude = float(target_payload.get("destination_longitude", event.destination_longitude))
        event.transport_mode = cast(Any, str(target_payload.get("transport_mode", event.transport_mode)))
        event.event_id = target_alert_id
        event.chain_tx_id = cast(str | None, target_record.get("chain_tx_id")) or cast(str | None, chain_evidence.get("log_tx_id"))
        event.chain_mode = cast(str | None, target_record.get("chain_mode"))
        event.chain_logged_at = cast(str | None, target_record.get("chain_logged_at"))
        event.asset_id = cast(int | None, target_record.get("asset_id")) or cast(int | None, chain_evidence.get("certificate_asset_id"))
        event.asset_tx_id = cast(str | None, target_record.get("asset_tx_id"))
        event.explorer_tx_url = algorand_service.explorer_tx_url(event.chain_tx_id)
        event.explorer_asset_url = algorand_service.explorer_asset_url(event.asset_id)

    tags = set(event.anomaly_tags)
    tags.add("manual_trigger")
    if request.sabotage:
        event.door_open = True
        event.shock_g = max(event.shock_g, 5.0)
        event.vibration_g = max(event.vibration_g, 2.5)
        event.speed_kmh = min(event.speed_kmh, 3.0)
        tags.add("sabotage")
        if target_alert_id:
            tags.add(f"sabotage_target:{target_alert_id}")

    score_map = {
        "LOW": 15.0,
        "MEDIUM": 45.0,
        "HIGH": 75.0,
        "CRITICAL": 95.0,
    }
    event.severity = cast(Any, severity)
    event.anomaly_score = score_map[severity]
    if request.sabotage and target_alert_id:
        inferred_severity = cast(str | None, chain_evidence.get("inferred_original_severity"))
        if inferred_severity in {"HIGH", "CRITICAL"}:
            tags.add(f"severity_from:{inferred_severity}")
        tags.add(f"severity_to:{severity}")
    event.anomaly_tags = sorted(tags)

    db_row_id = _persist_processed_event("manual", event)
    _log_event("MANUAL_INJECT[/ingest/manual-anomaly]", event, db_row_id=db_row_id)
    return event


@app.get("/telemetry/history", response_model=list[TelemetryEvent])
def telemetry_history(limit: int = Query(default=100, ge=1, le=2000)) -> list[TelemetryEvent]:
    return repository.list_events(limit=limit)


@app.get("/telemetry/history/{shipment_id}", response_model=list[TelemetryEvent])
def telemetry_history_by_shipment(shipment_id: str, limit: int = Query(default=100, ge=1, le=2000)) -> list[TelemetryEvent]:
    events = repository.list_events(limit=limit, shipment_id=shipment_id)
    if not events:
        return events

    latest_route_id = events[-1].route_id
    return [event for event in events if event.route_id == latest_route_id]


@app.get("/verify/{alert_id}", response_model=VerifyResponse)
def verify_alert(alert_id: str) -> VerifyResponse:
    record = repository.get_event_record(alert_id)
    if record is None:
        raise HTTPException(status_code=404, detail="alert_not_found")

    payload = cast(dict[str, Any], record["payload"])
    recomputed_hash = payload_sha256(canonical_payload(payload))
    chain_evidence = algorand_service.infer_alert_chain_evidence(alert_id)
    tx_id = cast(str | None, record["chain_tx_id"]) or cast(str | None, chain_evidence.get("log_tx_id"))
    stored_hash = cast(str | None, record["payload_hash"])
    box_hash = cast(str | None, chain_evidence.get("box_hash"))
    inferred_log_hash = cast(str | None, chain_evidence.get("log_payload_hash"))
    resolved_hash = box_hash or stored_hash or inferred_log_hash
    asset_id = cast(int | None, record["asset_id"]) or cast(int | None, chain_evidence.get("certificate_asset_id"))
    cert_result = algorand_service.verify_asset_certificate(
        alert_id=alert_id,
        asset_id=asset_id,
        expected_hash=recomputed_hash,
    )

    if not tx_id and resolved_hash is None and cert_result.get("status") == "UNAVAILABLE":
        return VerifyResponse(
            alert_id=alert_id,
            status="UNAVAILABLE",
            on_chain_hash=resolved_hash,
            recomputed_hash=recomputed_hash,
            tx_id=None,
            asset_id=asset_id,
            chain_mode=cast(str | None, record["chain_mode"]),
            explorer_tx_url=None,
            explorer_asset_url=algorand_service.explorer_asset_url(asset_id),
            certificate_status=cast(str | None, cert_result.get("status")),
            certificate_reason=cast(str | None, cert_result.get("reason")),
        )

    if resolved_hash is not None:
        status = "VERIFIED" if resolved_hash == recomputed_hash else "TAMPERED"
    elif cert_result.get("status") == "VERIFIED":
        status = "VERIFIED"
    elif cert_result.get("status") == "TAMPERED":
        status = "TAMPERED"
    else:
        status = "UNAVAILABLE"

    return VerifyResponse(
        alert_id=alert_id,
        status=status,
        on_chain_hash=resolved_hash,
        recomputed_hash=recomputed_hash,
        tx_id=tx_id,
        asset_id=asset_id,
        chain_mode=cast(str | None, record["chain_mode"]),
        explorer_tx_url=algorand_service.explorer_tx_url(tx_id),
        explorer_asset_url=algorand_service.explorer_asset_url(asset_id),
        certificate_status=cast(str | None, cert_result.get("status")),
        certificate_reason=cast(str | None, cert_result.get("reason")),
    )


@app.post("/alerts/{alert_id}/confirm")
def confirm_alert_on_chain(alert_id: str) -> dict[str, object]:
    record = repository.get_event_record(alert_id)
    if record is None:
        raise HTTPException(status_code=404, detail="alert_not_found")

    payload = cast(dict[str, Any], record["payload"])
    severity = payload.get("severity", "LOW")
    is_sabotage = _is_chain_backed_alert(alert_id) and str(severity).upper() not in {"HIGH", "CRITICAL"}
    payload_hash = payload_sha256(canonical_payload(payload))

    if severity in {"LOW", "MEDIUM"} and not is_sabotage:
        raise HTTPException(status_code=400, detail="on_chain_logging_requires_high_or_critical")

    if severity == "CRITICAL":
        atomic_result = algorand_service.log_critical_alert_atomic(alert_id, payload_hash)
        if not atomic_result.get("logged") or not atomic_result.get("minted"):
            error = str(atomic_result.get("error", "critical_atomic_group_failed"))
            raise HTTPException(status_code=502, detail=_format_chain_error(error))

        tx_id = atomic_result.get("chain_tx_id")
        asset_id = atomic_result.get("asset_id")
        asset_tx_id = atomic_result.get("asset_tx_id")
        repository.update_chain_metadata(
            alert_id,
            payload_hash=payload_hash,
            chain_tx_id=tx_id,
            chain_mode=atomic_result.get("chain_mode"),
            chain_logged_at=atomic_result.get("chain_logged_at"),
            asset_id=asset_id,
            asset_tx_id=asset_tx_id,
        )

        return {
            "alert_id": alert_id,
            "confirmed": True,
            "chain_mode": atomic_result.get("chain_mode"),
            "tx_id": tx_id,
            "asset_id": asset_id,
            "asset_tx_id": asset_tx_id,
            "explorer_tx_url": algorand_service.explorer_tx_url(tx_id),
            "explorer_asset_url": algorand_service.explorer_asset_url(asset_id),
        }

    result = algorand_service.log_alert(alert_id, severity, payload_hash)
    if not result.get("logged"):
        error = str(result.get("error", "chain_confirmation_failed"))
        raise HTTPException(status_code=502, detail=_format_chain_error(error))

    tx_id = result.get("chain_tx_id")
    repository.update_chain_metadata(
        alert_id,
        payload_hash=payload_hash,
        chain_tx_id=tx_id,
        chain_mode=result.get("chain_mode"),
        chain_logged_at=result.get("chain_logged_at"),
    )

    return {
        "alert_id": alert_id,
        "confirmed": True,
        "chain_mode": result.get("chain_mode"),
        "tx_id": tx_id,
        "explorer_tx_url": algorand_service.explorer_tx_url(tx_id),
    }


@app.post("/alerts/{alert_id}/certificate")
def mint_alert_certificate(alert_id: str) -> dict[str, object]:
    record = repository.get_event_record(alert_id)
    if record is None:
        raise HTTPException(status_code=404, detail="alert_not_found")

    payload = cast(dict[str, Any], record["payload"])
    severity = payload.get("severity", "LOW")
    is_sabotage = _is_chain_backed_alert(alert_id) and str(severity).upper() not in {"HIGH", "CRITICAL"}
    if severity != "CRITICAL" and not is_sabotage:
        raise HTTPException(status_code=400, detail="certificate_requires_critical")

    payload_hash = payload.get("payload_hash") or payload_sha256(canonical_payload(payload))
    minted = algorand_service.mint_critical_certificate(alert_id, payload_hash)
    if not minted.get("minted"):
        error = str(minted.get("error", "certificate_mint_failed"))
        raise HTTPException(status_code=502, detail=_format_chain_error(error))

    repository.update_chain_metadata(
        alert_id,
        payload_hash=payload_hash,
        asset_id=minted.get("asset_id"),
        asset_tx_id=minted.get("asset_tx_id"),
    )

    return {
        "alert_id": alert_id,
        "minted": True,
        "asset_id": minted.get("asset_id"),
        "asset_tx_id": minted.get("asset_tx_id"),
        "explorer_asset_url": algorand_service.explorer_asset_url(minted.get("asset_id")),
        "error": None,
    }


@app.get("/verify/certificate/{alert_id}")
def verify_certificate(alert_id: str) -> dict[str, object]:
    record = repository.get_event_record(alert_id)
    if record is None:
        raise HTTPException(status_code=404, detail="alert_not_found")

    payload = cast(dict[str, Any], record["payload"])
    recomputed_hash = payload_sha256(canonical_payload(payload))
    asset_id = cast(int | None, record["asset_id"])
    result = algorand_service.verify_asset_certificate(alert_id, asset_id, recomputed_hash)
    return {
        "alert_id": alert_id,
        "asset_id": asset_id,
        "status": result.get("status", "UNAVAILABLE"),
        "reason": result.get("reason", "unknown"),
        "explorer_asset_url": algorand_service.explorer_asset_url(asset_id),
    }


def main() -> None:
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    main()
