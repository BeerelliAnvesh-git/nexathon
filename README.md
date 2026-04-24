# Nexathon 2026

Full stack hybrid intelligence platform that combines **AI anomaly detection** with **Algorand-backed audit trails** for transparent, tamper-evident supply chain risk management.

<p align="center">
  <img src="assets/cover.png" alt="AI-Powered Supply Chain Risk Monitor Cover" width="100%" />
</p>

## Problem Statement Alignment (Project 2)

This project delivers the required outcomes for:

> **AI-Powered Supply Chain Risk Monitor**  
> Analyze off-chain logistics and transaction telemetry, detect anomalies/potential delays/fraud, and record verified risk alerts on Algorand for immutability and auditability.

Implemented scope includes:
- AI-assisted anomaly scoring (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`) from live logistics telemetry.
- Off-chain ingestion + streaming system with historical persistence.
- Algorand smart-contract-backed logging and critical certificate minting.
- Role-aware dashboard for supplier/admin/auditor workflows.
- Public verification interface for hash integrity and on-chain evidence checks.

## Why This App Stands Out (Wow Factors)

- **Always-live risk command center** powered by Server-Sent Events (SSE) for continuous telemetry updates.
- **Deep hybrid anomaly intelligence** combining deterministic logistics rules with ensemble ML inference.
- **Blockchain-grade accountability** where verified risk states are anchored and auditable on Algorand.
- **RBAC-driven multi-stakeholder operations** with role-aware controls across supplier/admin/auditor journeys.
- **Built-in stress testing** with sabotage injection and forced-critical simulation for incident readiness drills.
- **Hybrid trust model**: rich off-chain analytics + immutable on-chain evidence.
- **Severity-aware blockchain actions**:
  - `HIGH`: on-chain log via app call + box evidence.
  - `CRITICAL`: atomic group for app log + certificate asset mint.
- **Tamper intelligence**: canonical payload hashing and recomputation-based verification.
- **Incident simulation controls**: force critical events, manual anomalies, and sabotage-by-alert-ID workflows.
- **Real-time operations UX**: live SSE telemetry, geospatial tracks, risk trends, and audit-grade verification page.

## System Architecture

```mermaid
flowchart LR
    A[Telemetry Generator + Route Engine] --> B[Anomaly Scoring + Heuristic + ML Ensemble]
    B --> C[FastAPI Ingestion + Stream API]
    C --> D[(SQLite Event Store)]
    C --> E[Hash Canonicalization + SHA-256 Payload Digest]
    E --> F[Algorand Service]
    F --> G[Application Box Log & Risk Alert Evidence]
    F --> H[Critical Risk Certificate + Algorand Asset]
    C --> I[React Dashboard\nOverview / Map / Alerts / Verify]
    D --> I
    G --> I
    H --> I
```

### Core Flow
1. Telemetry is generated/ingested (speed, location, temperature, shock, battery, fuel, door state, ETA, etc.).
2. Heuristic scoring is blended with optional trained ML detector outputs.
3. Event payload is canonicalized and hashed.
4. High-confidence risks are anchored on Algorand.
5. Users verify integrity by recomputing hashes and checking chain evidence/certificates.

## Critical Features

### Real-Time Dashboard (SSE)
- Frontend subscribes to `/telemetry/stream` via SSE for low-latency live updates.
- Telemetry provider auto-reconnects on backend interruptions and seamlessly resumes stream consumption.
- Overview/Map/Alerts/Verify pages consume a shared live state for synchronized multi-view tracking.

### Hybrid Anomaly Detection (Heuristic + ML)
- Rule engine detects logistics anomalies such as delay patterns, cold-chain drift, door-open-in-transit, shock/vibration spikes, and power/fuel risk.
- Trained ensemble (`IsolationForest + LOF + PCA`) contributes model confidence signals and anomaly votes.
- Weighted fusion balances explainability (rules) with adaptive detection (ML) to reduce blind spots.

### Algorand Logging & Verification
- Telemetry payloads are canonicalized and SHA-256 hashed before blockchain interaction.
- `HIGH` alerts are logged through Algorand app calls with box-stored evidence.
- `CRITICAL` alerts execute atomic log+certificate mint flow to produce immutable risk certificates.
- Verification APIs recompute hashes and cross-check box/indexer/certificate evidence to label events as `VERIFIED`, `TAMPERED`, or `UNAVAILABLE`.

### RBAC Multi-Tracking + Sabotage/Critical Testing
- Role-based access control supports `supplier`, `admin`, and `auditor` personas.
- Dashboard tracks multiple shipments concurrently with route paths, alert states, and severity transitions.
- Admin-only controls enable `Force next CRITICAL` and sabotage-by-alert-ID injections for resilience testing.
- Sabotage simulation supports severity transitions and chain-evidence-aware validation flows.

### 1) AI Risk Detection Engine
- Rule-based risk tags (door-in-transit, cold-chain spikes, shock/vibration, low battery/fuel, delay, GPS anomalies).
- Optional trained ensemble detector (`IsolationForest + LOF + PCA reconstruction threshold`) with confidence tags.
- Weighted heuristic/model fusion for stable, explainable anomaly scores.

### 2) Realistic Off-Chain Data Layer
- Multi-route India shipment simulation (road + rail) with OSRM routing and local cache fallback.
- Simulation uses realism parameters derived from the [Logistics and Supply Chain Dataset from Kaggle](https://www.kaggle.com/datasets/datasetengineer/logistics-and-supply-chain-dataset).
- Live event stream over Server-Sent Events (`/telemetry/stream`).
- SQLite persistence for replay, verification, and dashboard history.

### 3) Blockchain Audit Layer (Algorand)
- Smart-contract app deployment support and box-based immutable hash logging.
- Atomic critical flow: on-chain alert log + certificate mint in one transaction group.
- Explorer deep links for transaction and asset proof.
- Evidence inference via app boxes + indexer transaction search.

### 4) Verification & Anti-Tamper
- Canonical payload normalization removes dynamic fields before hashing.
- `/verify/{alert_id}` compares recomputed digest vs on-chain/derived evidence.
- Certificate verification validates alert ID, payload hash, and metadata URL binding.
- Status outputs: `VERIFIED`, `TAMPERED`, `UNAVAILABLE`.

### 5) Role-Based Operations Dashboard
- Login with selectable roles: `supplier`, `admin`, `auditor`.
- Admin-only controls for force-critical and sabotage injection.
- Multi-page monitoring UX:
  - `Overview`: KPI cards, severity mix, risk trend, top impact factors.
  - `Map`: live shipment traces, severity-colored markers, fullscreen/fit/reset controls.
  - `Alerts`: on-chain confirmation and certificate actions.
  - `Verify`: public-style integrity and certificate checks.

## Screenshots

<p align="center">
  <img src="assets/overview.png" alt="Overview Dashboard" width="48%" />
  <img src="assets/map.png" alt="Map Dashboard" width="48%" />
</p>

<p align="center">
  <img src="assets/fullmap.png" alt="Full Map View" width="48%" />
  <img src="assets/confusion_matrix.png" alt="Model Evaluation Matrix" width="48%" />
</p>

## Tech Stack

- **Frontend**: React 19, TypeScript, Vite, React Leaflet, Recharts, shadcn/ui.
- **Backend**: FastAPI, Pydantic, SQLite, NumPy, scikit-learn, joblib.
- **Blockchain**: py-algorand-sdk, Algod/Indexer integration, app calls + asset minting.
- **Data/Routing**: OSRM, polyline decoding, geopy-assisted utilities.

## API Highlights

- Health & stream: `GET /health`, `GET /telemetry/stream`, `GET /telemetry/history`
- Ingestion: `POST /ingest/telemetry`, `POST /ingest/manual-anomaly`, `POST /api/force-critical-next`
- Alert actions: `POST /alerts/{alert_id}/confirm`, `POST /alerts/{alert_id}/certificate`
- Verification: `GET /verify/{alert_id}`, `GET /verify/certificate/{alert_id}`

## Repository Layout

- `backend/main.py` — API orchestration, event lifecycle, chain trigger logic.
- `backend/anomaly/` — schemas, scoring engine, trained model integration, hashing, repository.
- `backend/algorand/service.py` — app logging, atomic critical logging+mint, evidence lookup, verification.
- `backend/fake_data/` — realistic telemetry generation, route specs, OSRM client/cache.
- `backend/scripts/` — localnet bootstrap helpers (mnemonic, app deploy, app funding).
- `frontend/src/pages/` — overview, map, alerts, verify, login experiences.
- `frontend/src/providers/` — auth + live telemetry context/state.

## Quick Start

### 1) Start Algorand LocalNet
```bash
cd backend
algokit localnet start
```

### 2) Bootstrap Algorand App
```bash
cd backend
uv run python scripts/print_localnet_admin_mnemonic.py
uv run python scripts/deploy_logging_app.py
uv run python scripts/fund_app_address.py
```

### 3) Configure Environment
Backend `.env` minimum:
- `ALGO_NETWORK=localnet`
- `ALGO_ALGOD_URL=http://localhost:4001`
- `ALGO_ALGOD_TOKEN=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`
- `ALGO_INDEXER_URL=http://localhost:8980`
- `ALGO_INDEXER_TOKEN=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`
- `ALGO_ADMIN_MNEMONIC=<from script>`
- `ALGO_APP_ID=<from deploy script>`
- `ALGO_EXPLORER_BASE=http://localhost:8980`

Frontend `.env` minimum:
- `VITE_ALGO_ALGOD_URL=http://localhost:4001`
- `VITE_ALGO_ALGOD_TOKEN=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`
- `VITE_ALGO_EXPLORER_BASE=http://localhost:8980`

### 4) Run the App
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

## Learning Outcomes Demonstrated

- Integrates AI inference with blockchain-backed accountability.
- Implements a hybrid on-chain/off-chain architecture suitable for real operations.
- Delivers anomaly detection + operational analytics with explainable risk tagging.
- Produces verifiable, immutable audit trails for critical supply-chain events.
- Supports multi-stakeholder workflows through role-aware dashboards.

## Real-World Value

This platform helps logistics operators and auditors move from **reactive incident response** to **proactive risk management**. By combining predictive telemetry intelligence with immutable Algorand evidence, it strengthens trust, reduces fraud windows, and improves coordination across decentralized supply networks.
