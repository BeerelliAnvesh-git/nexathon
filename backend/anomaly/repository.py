from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, cast

from .schemas import TelemetryEvent


class SQLiteTelemetryRepository:
    def __init__(self, db_path: str = "telemetry.db") -> None:
        self.db_path = str(Path(db_path).resolve())
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS telemetry_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL UNIQUE,
                    shipment_id TEXT NOT NULL,
                    route_id TEXT NOT NULL,
                    transport_mode TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    anomaly_score REAL NOT NULL,
                    payload_hash TEXT,
                    chain_tx_id TEXT,
                    chain_mode TEXT,
                    chain_logged_at TEXT,
                    asset_id INTEGER,
                    asset_tx_id TEXT,
                    payload_json TEXT NOT NULL,
                    source TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            self._ensure_column(connection, "telemetry_events", "payload_hash", "TEXT")
            self._ensure_column(connection, "telemetry_events", "chain_tx_id", "TEXT")
            self._ensure_column(connection, "telemetry_events", "chain_mode", "TEXT")
            self._ensure_column(connection, "telemetry_events", "chain_logged_at", "TEXT")
            self._ensure_column(connection, "telemetry_events", "asset_id", "INTEGER")
            self._ensure_column(connection, "telemetry_events", "asset_tx_id", "TEXT")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_shipment_id ON telemetry_events(shipment_id)")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_route_id ON telemetry_events(route_id)")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_timestamp ON telemetry_events(timestamp)")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_event_id ON telemetry_events(event_id)")

    @staticmethod
    def _ensure_column(connection: sqlite3.Connection, table: str, column_name: str, column_type: str) -> None:
        rows = connection.execute(f"PRAGMA table_info({table})").fetchall()
        existing_columns = {row[1] for row in rows}
        if column_name in existing_columns:
            return
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {column_name} {column_type}")

    def save_event(self, event: TelemetryEvent, source: str) -> int:
        payload = json.dumps(event.model_dump(), separators=(",", ":"), sort_keys=True)
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT OR REPLACE INTO telemetry_events(
                    event_id, shipment_id, route_id, transport_mode, timestamp,
                    severity, anomaly_score, payload_hash, chain_tx_id, chain_mode,
                    chain_logged_at, asset_id, asset_tx_id, payload_json, source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.shipment_id,
                    event.route_id,
                    event.transport_mode,
                    event.timestamp,
                    event.severity,
                    event.anomaly_score,
                    event.payload_hash,
                    event.chain_tx_id,
                    event.chain_mode,
                    event.chain_logged_at,
                    event.asset_id,
                    event.asset_tx_id,
                    payload,
                    source,
                ),
            )
            return int(cursor.lastrowid or 0)

    def list_events(self, limit: int = 100, shipment_id: str | None = None) -> list[TelemetryEvent]:
        base_query = "SELECT payload_json FROM telemetry_events"
        params: list[object] = []
        if shipment_id:
            base_query += " WHERE shipment_id = ?"
            params.append(shipment_id)

        base_query += " ORDER BY id DESC LIMIT ?"
        params.append(limit)

        with self._connect() as connection:
            rows = connection.execute(base_query, tuple(params)).fetchall()

        events = [TelemetryEvent(**json.loads(row[0])) for row in rows]
        events.reverse()
        return events

    def clear_events(self) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM telemetry_events")

    def get_event_record(self, event_id: str) -> dict[str, object] | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT event_id, payload_json, payload_hash, chain_tx_id, chain_mode,
                       chain_logged_at, asset_id, asset_tx_id
                FROM telemetry_events
                WHERE event_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (event_id,),
            ).fetchone()

        if row is None:
            return None

        payload = json.loads(row[1])
        return {
            "event_id": row[0],
            "payload": payload,
            "payload_hash": row[2],
            "chain_tx_id": row[3],
            "chain_mode": row[4],
            "chain_logged_at": row[5],
            "asset_id": row[6],
            "asset_tx_id": row[7],
        }

    def update_chain_metadata(
        self,
        event_id: str,
        *,
        payload_hash: str | None = None,
        chain_tx_id: str | None = None,
        chain_mode: str | None = None,
        chain_logged_at: str | None = None,
        asset_id: int | None = None,
        asset_tx_id: str | None = None,
    ) -> None:
        record = self.get_event_record(event_id)
        if record is None:
            return

        payload = cast(dict[str, Any], record["payload"])
        if payload_hash is not None:
            payload["payload_hash"] = payload_hash
        if chain_tx_id is not None:
            payload["chain_tx_id"] = chain_tx_id
        if chain_mode is not None:
            payload["chain_mode"] = chain_mode
        if chain_logged_at is not None:
            payload["chain_logged_at"] = chain_logged_at
        if asset_id is not None:
            payload["asset_id"] = asset_id
        if asset_tx_id is not None:
            payload["asset_tx_id"] = asset_tx_id

        payload_json = json.dumps(payload, separators=(",", ":"), sort_keys=True)

        with self._connect() as connection:
            connection.execute(
                """
                UPDATE telemetry_events
                SET payload_hash = COALESCE(?, payload_hash),
                    chain_tx_id = COALESCE(?, chain_tx_id),
                    chain_mode = COALESCE(?, chain_mode),
                    chain_logged_at = COALESCE(?, chain_logged_at),
                    asset_id = COALESCE(?, asset_id),
                    asset_tx_id = COALESCE(?, asset_tx_id),
                    payload_json = ?
                WHERE event_id = ?
                """,
                (
                    payload_hash,
                    chain_tx_id,
                    chain_mode,
                    chain_logged_at,
                    asset_id,
                    asset_tx_id,
                    payload_json,
                    event_id,
                ),
            )
