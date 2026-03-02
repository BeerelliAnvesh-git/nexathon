# Nexathon — Supply Chain Risk Monitor (Algorand + AI)

Nexathon is a full-stack telemetry monitoring platform with synthetic shipment streams, anomaly scoring, and Algorand-backed evidence for high-risk events.

## Core Features

- Live shipment telemetry with route movement and sensor simulation.
- Heuristic + optional ML anomaly scoring into `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`.
- On-chain anchoring:
  - `HIGH`: app call + box hash log
  - `CRITICAL`: log + certificate mint flow
- Verification workflows for hash integrity, chain evidence, and certificate checks.
- Chain-evidence sabotage handling (not metadata-tag-only).
- Dashboard pages: `overview`, `map`, `alerts`, `verify`, `login`.
- Table pagination across the dashboard tables.

## Stack

- Backend: FastAPI, SQLite, py-algorand-sdk, NumPy/scikit-learn/joblib
- Frontend: React 19, TypeScript, Vite, React Leaflet, Recharts, shadcn/ui
- Chain infra: AlgoKit LocalNet (`algod`, `kmd`, `indexer`)

## Quick Start (Codespaces or Local)

### 1) Start LocalNet

```bash
cd backend
algokit localnet start
```

If chain state is broken:

```bash
cd backend
algokit localnet reset
algokit localnet start
```

### 2) Get Admin Mnemonic (script)

```bash
cd backend
uv run python scripts/print_localnet_admin_mnemonic.py
```

Use the printed `ALGO_ADMIN_MNEMONIC` in `backend/.env`.

### 3) Deploy Logging App (script)

```bash
cd backend
uv run python scripts/deploy_logging_app.py
```

Paste mnemonic when prompted, then copy printed `ALGO_APP_ID` to `backend/.env`.

### 4) Fund App Address for Box Ops (script)

```bash
cd backend
uv run python scripts/fund_app_address.py
```

Paste mnemonic + app id when prompted.

### 5) Configure Environment

Required backend keys in `backend/.env`:

- `ALGO_NETWORK=localnet`
- `ALGO_ALGOD_URL=http://localhost:4001`
- `ALGO_ALGOD_TOKEN=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`
- `ALGO_INDEXER_URL=http://localhost:8980`
- `ALGO_INDEXER_TOKEN=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`
- `ALGO_ADMIN_MNEMONIC=<from script>`
- `ALGO_APP_ID=<from deploy script>`
- `ALGO_ARC4_METHOD=log_alert(string,string,string)void`
- `ALGO_EXPLORER_BASE=http://localhost:8980`

Required frontend keys in `frontend/.env`:

- `VITE_ALGO_ALGOD_URL=http://localhost:4001`
- `VITE_ALGO_ALGOD_TOKEN=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`
- `VITE_ALGO_EXPLORER_BASE=http://localhost:8980`

### 6) Run Backend + Frontend

Backend:

```bash
cd backend
uv run python main.py
```

Frontend:

```bash
cd frontend
bun install
bun dev
```

## API Surface

- Health & stream: `GET /health`, `GET /telemetry/stream`, `GET /telemetry/history`
- Ingestion: `POST /ingest/telemetry`, `POST /ingest/manual-anomaly`, `POST /api/force-critical-next`
- Alerts: `POST /alerts/{alert_id}/confirm`, `POST /alerts/{alert_id}/certificate`
- Verify: `GET /verify/{alert_id}`, `GET /verify/certificate/{alert_id}`

## Troubleshooting

- `invalid_admin_mnemonic`: regenerate mnemonic via `scripts/print_localnet_admin_mnemonic.py`.
- `missing_or_invalid_app_id` / `algorand_not_ready`: redeploy app and update `ALGO_APP_ID`.
- Box/min-balance failures: run `scripts/fund_app_address.py`.
- LocalNet reset changed chain state: redo mnemonic/app-id/funding steps.

## Repository Layout

- `backend/main.py`: API routes + orchestration
- `backend/algorand/service.py`: Algorand interactions + chain evidence lookup
- `backend/anomaly/`: schemas, hashing, scoring, storage
- `backend/fake_data/`: telemetry generation + routing
- `backend/scripts/`: LocalNet setup helper scripts
- `frontend/src/pages/`: dashboard pages
- `frontend/src/components/`: UI building blocks + pagination component
