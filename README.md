# Nexathon — Supply Chain Risk Monitor (Algorand + AI)

Full-stack telemetry risk monitoring app with:
- synthetic multi-shipment live streams,
- heuristic + ML anomaly scoring,
- on-chain logging and certificate minting on Algorand LocalNet,
- tamper/sabotage verification flows in UI.

## Tech Stack

- **Backend**: FastAPI, Pydantic, SQLite, py-algorand-sdk, NumPy / scikit-learn / joblib
- **Frontend**: React 19, TypeScript, Vite, React Router, Recharts, React Leaflet, shadcn/ui
- **Blockchain**: AlgoKit LocalNet (`algod`, `indexer`, `kmd`, `conduit`, `postgres`)
- **Dev Environment**: GitHub Codespaces (recommended), `uv` for Python, `bun` for frontend

---

## What the App Does

### 1) Authentication + Roles
- Lightweight client-side login (`supplier`, `admin`, `auditor`) with localStorage persistence.
- Sidebar role switcher and live status in dashboard shell.

### 2) Live Telemetry Generation
- Generates shipment events across India road/train routes.
- Uses OSRM route geometry (with cache) and simulates:
  - GPS, speed, heading, ETA/progress,
  - temperature/humidity/pressure,
  - shock/vibration/door/battery/fuel/light/CO2.
- Supports forced anomalies and forced next-critical trigger.

### 3) Anomaly Scoring
- **Heuristic scorer** (door in transit, temp spikes, shock, low battery/fuel, delay, GPS jump, CO2, etc.).
- **Optional ML ensemble** (`Isolation Forest + LOF + PCA reconstruction`) when artifacts are present.
- Final severity buckets:
  - `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`.

### 4) On-chain Risk Anchoring (Algorand)
- For `HIGH`: writes app-call + box storage (`alert_id -> payload_hash`).
- For `CRITICAL`: atomic group:
  - app log transaction,
  - ASA certificate mint transaction.
- Explorer links are generated as Indexer API URLs:
  - `/v2/transactions/{txId}`
  - `/v2/assets/{assetId}`

### 5) Alerts Operations
- Alerts table with status (`PENDING`, `LOGGED`, `CERTIFIED`).
- Admin actions per alert:
  - `Log on-chain`
  - `Mint certificate`
- Manual sabotage injection by target alert ID with selectable resulting severity.

### 6) Verification
- Recomputes hash from canonical payload (dynamic fields removed).
- Cross-checks against:
  - app box hash,
  - log transaction note,
  - certificate note + ASA metadata.
- Returns `VERIFIED`, `TAMPERED`, or `UNAVAILABLE` with certificate reason fields.

### 7) Sabotage Detection Rule (current behavior)
Sabotage is considered **chain-derived** when:
- there is chain evidence for an alert ID (`log tx`, `box hash`, or `certificate asset`), **and**
- current severity is **not** `HIGH`/`CRITICAL`.

This intentionally avoids trusting local metadata-only sabotage tags.

### 8) Map + Analytics UX
- Live map with all traversed markers and color-coded path segments:
  - green (`LOW`), orange (`MEDIUM/HIGH`), red (`CRITICAL`)
- Source marker gray, destination blue.
- Overview charts: risk trend, speed trend, severity mix, top risk factors.

---

## Repository Layout

```text
backend/
  main.py                    # FastAPI app and API routes
  algorand/service.py        # Algorand clients, tx build/submit, chain evidence lookup
  anomaly/                   # schemas, scoring, model detector, hashing, sqlite repo
  fake_data/                 # route specs, OSRM integration, telemetry generator
  .env                       # backend env config

frontend/
  src/App.tsx                # routes
  src/layout/                # dashboard shell + sidebar
  src/pages/                 # login, overview, map, alerts, verify
  src/providers/             # auth, theme, telemetry stream context
  .env                       # frontend env config
```

---

## API Overview (backend)

### Health + Streams
- `GET /health` — backend + Algorand module status
- `GET /telemetry/stream?interval_ms=...` — SSE live stream
- `GET /telemetry/history?limit=...` — recent events
- `GET /telemetry/history/{shipment_id}?limit=...` — by shipment
- `GET /api/shipments` — shipment IDs

### Ingestion + Injection
- `POST /ingest/telemetry` — ingest external telemetry event
- `POST /ingest/manual-anomaly` — inject anomaly/sabotage (optionally target existing alert ID)
- `POST /api/force-critical-next` — arm next live event as critical

### On-chain Actions
- `POST /alerts/{alert_id}/confirm` — log on-chain
- `POST /alerts/{alert_id}/certificate` — mint certificate

### Verification
- `GET /verify/{alert_id}` — full verify response
- `GET /verify/certificate/{alert_id}` — cert-only verification

---

## Run Locally in GitHub Codespaces

## 1) Start AlgoKit LocalNet
From `backend/`:

```bash
algokit localnet start
```

If needed (fresh reset):

```bash
algokit localnet reset
algokit localnet start
```

Check containers/ports:

```bash
docker ps
```

Expected key ports:
- `4001` algod
- `4002` kmd
- `8980` indexer

## 2) Derive Backend `.env` Values

### ALGO_ALGOD_URL
- Local: `http://localhost:4001`
- Codespaces forwarded: `https://<codespace>-4001.app.github.dev`

### ALGO_ALGOD_TOKEN
LocalNet default:

```text
aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
```

### ALGO_INDEXER_URL
- Local: `http://localhost:8980`
- Codespaces forwarded: `https://<codespace>-8980.app.github.dev`

### ALGO_INDEXER_TOKEN
LocalNet default (same 64 `a` token).

### ALGO_ADMIN_MNEMONIC (funded LocalNet account)
Use KMD on port `4002`:

```bash
cd backend
./.venv/bin/python - <<'PY'
from algosdk.kmd import KMDClient
from algosdk import mnemonic

kmd = KMDClient(
    "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "http://localhost:4002",
)
wallet = next(w for w in kmd.list_wallets() if w["name"] == "unencrypted-default-wallet")
handle = kmd.init_wallet_handle(wallet["id"], "")
addr = kmd.list_keys(handle)[0]
pk = kmd.export_key(handle, "", addr)
print(mnemonic.from_private_key(pk))
PY
```

### ALGO_APP_ID (box-storage app ID)
After `localnet reset`, app IDs reset. Deploy your app and use the created ID.

If you need a quick minimal app deployment (for this repo’s box logging flow), run:

```bash
cd backend
./.venv/bin/python - <<'PY'
import base64
from algosdk import account, mnemonic
from algosdk.v2client import algod
from algosdk.transaction import ApplicationCreateTxn, StateSchema, OnComplete, wait_for_confirmation

ALGOD_URL = "http://localhost:4001"
ALGOD_TOKEN = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
ADMIN_MN = "<PASTE_ADMIN_MNEMONIC>"

approval_teal = """#pragma version 8
txn ApplicationID
int 0
==
bnz create

txn OnCompletion
int NoOp
==
assert

txna ApplicationArgs 0
txna ApplicationArgs 1
box_put

int 1
return

create:
int 1
return
"""

clear_teal = """#pragma version 8
int 1
return
"""

client = algod.AlgodClient(ALGOD_TOKEN, ALGOD_URL)
private_key = mnemonic.to_private_key(ADMIN_MN)
address = account.address_from_private_key(private_key)

approval = base64.b64decode(client.compile(approval_teal)["result"])
clear = base64.b64decode(client.compile(clear_teal)["result"])
params = client.suggested_params()

txn = ApplicationCreateTxn(
    sender=address,
    sp=params,
    on_complete=OnComplete.NoOpOC,
    approval_program=approval,
    clear_program=clear,
    global_schema=StateSchema(0, 0),
    local_schema=StateSchema(0, 0),
)

signed = txn.sign(private_key)
txid = client.send_transaction(signed)
confirmed = wait_for_confirmation(client, txid, 8)
print("ALGO_APP_ID=", confirmed.get("application-index"))
PY
```

### Fund app address for box minimum balance

```bash
cd backend
./.venv/bin/python - <<'PY'
from algosdk import account, mnemonic, logic
from algosdk.v2client import algod
from algosdk.transaction import PaymentTxn, wait_for_confirmation

ALGOD_URL = "http://localhost:4001"
ALGOD_TOKEN = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
ADMIN_MN = "<PASTE_ADMIN_MNEMONIC>"
APP_ID = <PASTE_ALGO_APP_ID>

client = algod.AlgodClient(ALGOD_TOKEN, ALGOD_URL)
pk = mnemonic.to_private_key(ADMIN_MN)
sender = account.address_from_private_key(pk)
receiver = logic.get_application_address(APP_ID)

sp = client.suggested_params()
txn = PaymentTxn(sender=sender, sp=sp, receiver=receiver, amt=2_000_000)
wait_for_confirmation(client, client.send_transaction(txn.sign(pk)), 8)
print("Funded app address:", receiver)
PY
```

### ALGO_EXPLORER_BASE
Use indexer host base (no trailing slash):
- Local: `http://localhost:8980`
- Codespaces: `https://<codespace>-8980.app.github.dev`

---

## 3) Backend `.env` Example

```dotenv
ALGO_NETWORK=localnet
ALGO_ALGOD_URL=http://localhost:4001
ALGO_ALGOD_TOKEN=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
ALGO_INDEXER_URL=http://localhost:8980
ALGO_INDEXER_TOKEN=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
ALGO_ADMIN_MNEMONIC=<25-word mnemonic>
ALGO_APP_ID=<deployed app id>
ALGO_ARC4_METHOD=log_alert(string,string,string)void
ALGO_EXPLORER_BASE=http://localhost:8980
```

## 4) Frontend `.env` Example

```dotenv
VITE_ALGO_ALGOD_URL=http://localhost:4001
VITE_ALGO_ALGOD_TOKEN=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
VITE_ALGO_EXPLORER_BASE=http://localhost:8980
```

> In Codespaces, replace `localhost` with forwarded `https://<codespace>-<port>.app.github.dev` where needed.

---

## 5) Start Services

### Backend

```bash
cd backend
uv run python main.py
```

Backend runs on `http://127.0.0.1:8000`.

### Frontend

```bash
cd frontend
bun install
bun dev
```

Vite runs on `5173` and proxies API routes to backend `8000`.

---

## Verification + Sabotage Semantics

- Payload verification uses canonical JSON hash (dynamic fields excluded).
- Chain evidence is inferred by alert ID from:
  - app box hash,
  - app-call transaction notes (`risk-alert`),
  - certificate transaction notes (`risk-certificate`).
- Current sabotage interpretation in UI/API operations:
  - if chain evidence exists for an ID but current severity downgraded from chain-backed expectation (`HIGH/CRITICAL`) => treated as sabotage-like downgrade.

---

## Troubleshooting

### `invalid_admin_mnemonic`
- Re-derive whale mnemonic from KMD (`4002`) and update `.env`.

### `algorand_not_ready` / `missing_or_invalid_app_id`
- Ensure `ALGO_APP_ID` is set and app exists on current LocalNet.
- If LocalNet was reset, redeploy app and update `ALGO_APP_ID`.

### Box log fails with min balance error
- Fund app address (see app funding step above).

### Indexer URL `/tx/...` returns Not Found
- Indexer is API, not explorer UI.
- Use `/v2/transactions/{txid}` and `/v2/assets/{assetId}` endpoints.

---

## Notes

- `frontend/src/pages` currently contains active dashboard pages: `overview`, `map`, `alerts`, `verify`, and `login`.
- Telemetry history in provider is capped to latest `300` events for UI responsiveness.
- On shutdown, backend clears in-memory and SQLite telemetry event data by design.
