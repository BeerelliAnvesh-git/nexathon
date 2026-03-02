from __future__ import annotations

import base64
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from algosdk import account, mnemonic
from algosdk.atomic_transaction_composer import AccountTransactionSigner, AtomicTransactionComposer, TransactionWithSigner
from algosdk.error import AlgodHTTPError, WrongMnemonicLengthError
from algosdk.transaction import ApplicationNoOpTxn, AssetConfigTxn, SuggestedParams, wait_for_confirmation
from algosdk.v2client import algod, indexer
from dotenv import load_dotenv


load_dotenv(dotenv_path=Path(__file__).resolve().parents[1] / ".env", override=False)


class AlgorandService:
    def __init__(self) -> None:
        self.algod_address = os.getenv("ALGO_ALGOD_URL", "https://testnet-api.algonode.cloud")
        self.algod_token = os.getenv("ALGO_ALGOD_TOKEN", "")
        self.indexer_address = os.getenv("ALGO_INDEXER_URL", "https://testnet-idx.4160.nodely.dev")
        self.indexer_token = os.getenv("ALGO_INDEXER_TOKEN", "")
        self.explorer_base = os.getenv("ALGO_EXPLORER_BASE", "https://testnet.explorer.perawallet.app")

        self.network = os.getenv("ALGO_NETWORK", "testnet").lower()
        self.admin_mnemonic = os.getenv("ALGO_ADMIN_MNEMONIC")
        self.app_id = int(os.getenv("ALGO_APP_ID", "0"))
        self.min_confirm_rounds = int(os.getenv("ALGO_WAIT_ROUNDS", "6"))

        self.admin_private_key: str | None = None
        self.admin_address: str | None = None
        self.algod_client: algod.AlgodClient | None = None
        self.indexer_client: indexer.IndexerClient | None = None
        self.signer: AccountTransactionSigner | None = None
        self.config_error: str | None = None

        if self.admin_mnemonic:
            try:
                self.admin_private_key = mnemonic.to_private_key(self.admin_mnemonic)
                self.admin_address = account.address_from_private_key(self.admin_private_key)
                self.signer = AccountTransactionSigner(self.admin_private_key)
            except WrongMnemonicLengthError:
                self.config_error = "invalid_admin_mnemonic_length_expected_25_words"
                self.admin_private_key = None
                self.admin_address = None
                self.signer = None
            except Exception:
                self.config_error = "invalid_admin_mnemonic"
                self.admin_private_key = None
                self.admin_address = None
                self.signer = None
        else:
            self.config_error = "missing_admin_mnemonic"

        try:
            self.algod_client = algod.AlgodClient(self.algod_token, self.algod_address)
            self.indexer_client = indexer.IndexerClient(self.indexer_token, self.indexer_address)
        except Exception:
            self.algod_client = None
            self.indexer_client = None

    @property
    def enabled(self) -> bool:
        return (
            self.app_id > 0
            and self.admin_private_key is not None
            and self.admin_address is not None
            and self.algod_client is not None
        )

    def health(self) -> dict[str, str]:
        if not self.enabled:
            result = {
                "status": "not_configured",
                "module": "algorand",
                "network": self.network,
                "mode": "box_storage_app",
            }
            if self.config_error:
                result["error"] = self.config_error
            elif self.app_id <= 0:
                result["error"] = "missing_or_invalid_app_id"
            return result
        return {
            "status": "configured",
            "module": "algorand",
            "network": self.network,
            "mode": "box_storage_app",
            "admin_address": self.admin_address or "",
        }

    def explorer_tx_url(self, tx_id: str | None) -> str | None:
        if not tx_id:
            return None
        return f"{self.explorer_base}/v2/transactions/{tx_id}"

    def explorer_asset_url(self, asset_id: int | None) -> str | None:
        if asset_id is None:
            return None
        return f"{self.explorer_base}/v2/assets/{asset_id}"

    def log_alert(self, alert_id: str, severity: str, payload_hash: str) -> dict[str, Any]:
        if not self.enabled:
            return {
                "logged": False,
                "chain_mode": None,
                "chain_tx_id": None,
                "chain_logged_at": None,
                "error": self.config_error or "algorand_not_configured_or_missing_app_id",
            }

        chain_logged_at = datetime.now(UTC).isoformat()
        try:
            tx_id = self._log_via_box_storage(alert_id, severity, payload_hash)
            return {
                "logged": True,
                "chain_mode": "app",
                "chain_tx_id": tx_id,
                "chain_logged_at": chain_logged_at,
                "error": None,
            }
        except Exception as err:
            return {
                "logged": False,
                "chain_mode": "app",
                "chain_tx_id": None,
                "chain_logged_at": None,
                "error": str(err),
            }

    def log_critical_alert_atomic(self, alert_id: str, payload_hash: str) -> dict[str, Any]:
        if not self.enabled or self.algod_client is None or self.signer is None or self.admin_address is None:
            return {
                "logged": False,
                "minted": False,
                "chain_mode": "app",
                "chain_tx_id": None,
                "asset_tx_id": None,
                "asset_id": None,
                "chain_logged_at": None,
                "error": self.config_error or "algorand_not_ready",
            }

        params = self.algod_client.suggested_params()
        composer = AtomicTransactionComposer()

        log_txn = self._build_log_txn(params, alert_id, "CRITICAL", payload_hash)
        asset_txn = self._build_asset_txn(params, alert_id, payload_hash)

        composer.add_transaction(TransactionWithSigner(log_txn, self.signer))
        composer.add_transaction(TransactionWithSigner(asset_txn, self.signer))

        try:
            result = composer.execute(self.algod_client, self.min_confirm_rounds)
            log_tx_id = result.tx_ids[0]
            asset_tx_id = result.tx_ids[1]
            asset_id = self._read_asset_id(asset_tx_id)
            if asset_id is None:
                raise RuntimeError("atomic_group_committed_but_asset_id_missing")

            return {
                "logged": True,
                "minted": True,
                "chain_mode": "app",
                "chain_tx_id": log_tx_id,
                "asset_tx_id": asset_tx_id,
                "asset_id": asset_id,
                "chain_logged_at": datetime.now(UTC).isoformat(),
                "error": None,
            }
        except Exception as err:
            return {
                "logged": False,
                "minted": False,
                "chain_mode": "app",
                "chain_tx_id": None,
                "asset_tx_id": None,
                "asset_id": None,
                "chain_logged_at": None,
                "error": str(err),
            }

    def _log_via_box_storage(self, alert_id: str, severity: str, payload_hash: str) -> str:
        if not self.enabled or self.algod_client is None or self.signer is None or self.admin_address is None:
            raise RuntimeError("algorand_not_ready")
        params = self.algod_client.suggested_params()
        txn = self._build_log_txn(params, alert_id, severity, payload_hash)
        composer = AtomicTransactionComposer()
        composer.add_transaction(TransactionWithSigner(txn, self.signer))
        result = composer.execute(self.algod_client, self.min_confirm_rounds)
        return result.tx_ids[0]

    def _build_log_txn(self, params: SuggestedParams, alert_id: str, severity: str, payload_hash: str) -> ApplicationNoOpTxn:
        if self.admin_address is None:
            raise RuntimeError("missing_admin_address")
        severity_value = self._severity_to_int(severity)
        return ApplicationNoOpTxn(
            sender=self.admin_address,
            sp=params,
            index=self.app_id,
            app_args=[
                alert_id.encode("utf-8"),
                payload_hash.encode("utf-8"),
                int(severity_value).to_bytes(8, "big"),
            ],
            boxes=[(self.app_id, alert_id.encode("utf-8"))],
            note=self._alert_note(alert_id, severity, payload_hash).encode("utf-8"),
        )

    def _build_asset_txn(self, params: SuggestedParams, alert_id: str, payload_hash: str) -> AssetConfigTxn:
        if self.admin_address is None:
            raise RuntimeError("missing_admin_address")

        asset_name = f"RISK-CERT-{alert_id[:22]}"
        note = json.dumps(
            {
                "type": "risk-certificate",
                "alert_id": alert_id,
                "payload_hash": payload_hash,
                "network": self.network,
                "timestamp": datetime.now(UTC).isoformat(),
            },
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")

        return AssetConfigTxn(
            sender=self.admin_address,
            sp=params,
            total=1,
            default_frozen=False,
            unit_name="RISKCERT",
            asset_name=asset_name,
            manager=self.admin_address,
            reserve=self.admin_address,
            freeze=self.admin_address,
            clawback=self.admin_address,
            decimals=0,
            url=f"risk://alert/{alert_id}",
            note=note,
        )

    def _read_asset_id(self, tx_id: str) -> int | None:
        if self.algod_client is None:
            return None
        try:
            pending = self.algod_client.pending_transaction_info(tx_id)
            asset_index = int(pending.get("asset-index", 0) or 0)
            return asset_index if asset_index > 0 else None
        except Exception:
            return None

    @staticmethod
    def _severity_to_int(severity: str) -> int:
        normalized = severity.upper()
        if normalized == "CRITICAL":
            return 9
        if normalized == "HIGH":
            return 7
        if normalized == "MEDIUM":
            return 4
        return 2

    def mint_critical_certificate(self, alert_id: str, payload_hash: str) -> dict[str, Any]:
        if not self.enabled or self.algod_client is None or self.signer is None:
            return {
                "minted": False,
                "asset_id": None,
                "asset_tx_id": None,
                "error": self.config_error or "algorand_not_configured",
            }

        params = self.algod_client.suggested_params()
        txn = self._build_asset_txn(params, alert_id, payload_hash)
        composer = AtomicTransactionComposer()
        composer.add_transaction(TransactionWithSigner(txn, self.signer))

        try:
            result = composer.execute(self.algod_client, self.min_confirm_rounds)
            tx_id = result.tx_ids[0]
            asset_id = self._read_asset_id(tx_id)
        except Exception as err:
            return {
                "minted": False,
                "asset_id": None,
                "asset_tx_id": None,
                "error": str(err),
            }

        return {
            "minted": asset_id is not None,
            "asset_id": asset_id,
            "asset_tx_id": tx_id,
            "error": None if asset_id is not None else "asset_index_missing",
        }

    def read_box_hash(self, alert_id: str) -> str | None:
        if not self.enabled or self.algod_client is None:
            return None
        try:
            response = self.algod_client.application_box_by_name(self.app_id, alert_id.encode("utf-8"))
            value = response.get("value")
            if value is None:
                return None
            if isinstance(value, bytes):
                return value.decode("utf-8")
            if isinstance(value, str):
                decoded = base64.b64decode(value)
                return decoded.decode("utf-8")
            return None
        except Exception:
            return None

    def find_log_transaction(self, alert_id: str) -> dict[str, Any] | None:
        if self.indexer_client is None or self.app_id <= 0:
            return None

        next_token: str | None = None
        note_prefix = f'{{"alert_id":"{alert_id}"'.encode("utf-8")
        for _ in range(20):
            params: dict[str, Any] = {
                "application_id": self.app_id,
                "txn_type": "appl",
                "limit": 200,
                "note_prefix": note_prefix,
            }
            if next_token:
                params["next_page"] = next_token

            result = self.indexer_client.search_transactions(**params)
            txns = result.get("transactions", [])
            for txn in txns:
                note_b64 = txn.get("note")
                if not note_b64:
                    continue
                try:
                    note_json = json.loads(base64.b64decode(note_b64).decode("utf-8"))
                except (ValueError, json.JSONDecodeError):
                    continue

                if (
                    str(note_json.get("type", "")) == "risk-alert"
                    and str(note_json.get("alert_id", "")) == alert_id
                ):
                    tx_id = str(txn.get("id", ""))
                    return {
                        "tx_id": tx_id or None,
                        "severity": str(note_json.get("severity", "")).upper() or None,
                        "payload_hash": str(note_json.get("payload_hash", "")) or None,
                    }

            next_token = result.get("next-token")
            if not next_token:
                break

        return None

    def find_certificate_transaction(self, alert_id: str) -> dict[str, Any] | None:
        if self.indexer_client is None or self.admin_address is None:
            return None

        next_token: str | None = None
        note_prefix = f'{{"alert_id":"{alert_id}"'.encode("utf-8")
        for _ in range(20):
            params: dict[str, Any] = {
                "address": self.admin_address,
                "txn_type": "acfg",
                "limit": 200,
                "note_prefix": note_prefix,
            }
            if next_token:
                params["next_page"] = next_token

            result = self.indexer_client.search_transactions(**params)
            txns = result.get("transactions", [])
            for txn in txns:
                note_b64 = txn.get("note")
                if not note_b64:
                    continue
                try:
                    note_json = json.loads(base64.b64decode(note_b64).decode("utf-8"))
                except (ValueError, json.JSONDecodeError):
                    continue

                if (
                    str(note_json.get("type", "")) == "risk-certificate"
                    and str(note_json.get("alert_id", "")) == alert_id
                ):
                    tx_id = str(txn.get("id", ""))
                    created_asset_index = int(txn.get("created-asset-index", 0) or 0)
                    return {
                        "tx_id": tx_id or None,
                        "asset_id": created_asset_index if created_asset_index > 0 else None,
                        "payload_hash": str(note_json.get("payload_hash", "")) or None,
                    }

            next_token = result.get("next-token")
            if not next_token:
                break

        return None

    def infer_alert_chain_evidence(self, alert_id: str) -> dict[str, Any]:
        box_hash = self.read_box_hash(alert_id)
        log_tx = self.find_log_transaction(alert_id)
        cert_tx = self.find_certificate_transaction(alert_id)

        inferred_severity: str | None = None
        if cert_tx and cert_tx.get("asset_id") is not None:
            inferred_severity = "CRITICAL"
        elif box_hash is not None or log_tx is not None:
            inferred_severity = "HIGH"

        return {
            "box_hash": box_hash,
            "log_tx_id": log_tx.get("tx_id") if log_tx else None,
            "log_payload_hash": log_tx.get("payload_hash") if log_tx else None,
            "certificate_asset_id": cert_tx.get("asset_id") if cert_tx else None,
            "certificate_tx_id": cert_tx.get("tx_id") if cert_tx else None,
            "certificate_payload_hash": cert_tx.get("payload_hash") if cert_tx else None,
            "inferred_original_severity": inferred_severity,
        }

    def verify_asset_certificate(self, alert_id: str, asset_id: int | None, expected_hash: str) -> dict[str, Any]:
        if asset_id is None:
            return {
                "status": "UNAVAILABLE",
                "reason": "missing_asset_id",
                "asset_id": None,
            }

        if self.indexer_client is None:
            return {
                "status": "UNAVAILABLE",
                "reason": "indexer_not_configured",
                "asset_id": asset_id,
            }

        try:
            asset_info = self.indexer_client.asset_info(asset_id)
            params = asset_info.get("asset", {}).get("params", {})

            search = self.indexer_client.search_transactions(asset_id=asset_id, txn_type="acfg")
            txns = search.get("transactions", [])
            creation_tx = txns[0] if txns else None

            if creation_tx is None:
                return {
                    "status": "UNAVAILABLE",
                    "reason": "asset_creation_tx_not_found",
                    "asset_id": asset_id,
                }

            note_b64 = creation_tx.get("note")
            if not note_b64:
                return {
                    "status": "TAMPERED",
                    "reason": "asset_note_missing",
                    "asset_id": asset_id,
                }

            decoded = base64.b64decode(note_b64).decode("utf-8")
            note_json = json.loads(decoded)

            note_alert_id = str(note_json.get("alert_id", ""))
            note_hash = str(note_json.get("payload_hash", ""))
            url = str(params.get("url", ""))
            url_matches = url == f"risk://alert/{alert_id}"

            if note_alert_id != alert_id or note_hash != expected_hash or not url_matches:
                return {
                    "status": "TAMPERED",
                    "reason": "asset_metadata_mismatch",
                    "asset_id": asset_id,
                }

            return {
                "status": "VERIFIED",
                "reason": "asset_metadata_verified",
                "asset_id": asset_id,
            }
        except (AlgodHTTPError, ValueError, json.JSONDecodeError, KeyError):
            return {
                "status": "UNAVAILABLE",
                "reason": "certificate_verification_error",
                "asset_id": asset_id,
            }

    def _alert_note(
        self,
        alert_id: str,
        severity: str,
        payload_hash: str,
    ) -> str:
        note: dict[str, Any] = {
            "type": "risk-alert",
            "alert_id": alert_id,
            "severity": severity,
            "payload_hash": payload_hash,
            "chain_mode": "app",
            "network": self.network,
            "timestamp": datetime.now(UTC).isoformat(),
        }

        return json.dumps(note, separators=(",", ":"), sort_keys=True)
