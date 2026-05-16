# LinkState — Network Circuit Management

A FastAPI-powered NOC tool for managing network circuit inventory, holistic health, and maintenance operations.

## Architecture

```
linkstate/
├── app/
│   ├── main.py              # FastAPI entrypoint + template routes
│   ├── config.py            # Pydantic-settings (env vars)
│   ├── database.py          # SQLModel/SQLite engine
│   ├── models.py            # Circuit + AdminState ORM model
│   ├── schemas/
│   │   ├── circuit.py       # CircuitRead, HolisticHealth, ComponentHealth
│   │   └── health.py        # IncidentRecord (triage view shape)
│   ├── api/v1/
│   │   ├── circuits.py      # GET /circuits, GET /circuits/{id}/health, PATCH admin-state
│   │   └── operations.py    # GET /operations/incidents
│   ├── services/
│   │   ├── jira_client.py   # Ticket lookup + LOA attachment fetch
│   │   └── grafana_client.py# Interface utilization + link state via Prometheus
│   └── templates/           # Jinja2 + Tailwind + HTMX
└── scripts/
    ├── import_circuits.py         # CSV import tool
    ├── import_circuits.csv.example# CSV template / test data
    └── seed_db.py                 # Programmatic sample data loader
```

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Copy and edit environment config (optional — runs in demo mode without it)
cp .env.example .env

# 3. Populate the database
#    Option A — import from CSV (recommended)
python scripts/import_circuits.py scripts/import_circuits.csv.example

#    Option B — load the built-in sample data programmatically
python scripts/seed_db.py

# 4. Run the server
uvicorn app.main:app --reload
```

Open http://localhost:8000 in your browser.

## UI

| Pane | Route | Description |
|------|-------|-------------|
| Link View | `/` | Paginated grid of all circuits, color-coded by health. Click any row for the drill-down slide-over. |
| Maintenance View | `/operations` | Active fires only — RED and YELLOW circuits with failing component details and Jira ticket links. |
| API Docs | `/docs` | Interactive Swagger UI for all endpoints. |

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/circuits` | Paginated circuit list (`?page=1&limit=50`) |
| `POST` | `/api/v1/circuits` | Register a new circuit |
| `GET` | `/api/v1/circuits/{id}/health` | Holistic health drill-down (Jira + Grafana) |
| `PATCH` | `/api/v1/circuits/{id}/admin-state` | State machine transition |
| `GET` | `/api/v1/operations/incidents` | Active RED/YELLOW incidents |
| `GET` | `/health` | App liveness + DB circuit count |

## Importing Circuits

Circuits are loaded into the LSDB via CSV. A template is provided at `scripts/import_circuits.csv.example`.

```bash
# Preview changes without writing anything
python scripts/import_circuits.py your_circuits.csv --dry-run

# Import, skipping any IDs already in the DB
python scripts/import_circuits.py your_circuits.csv

# Import and update existing records
python scripts/import_circuits.py your_circuits.csv --overwrite
```

**Required columns:** `id`, `provider`, `circuit_id`, `a_side_device`, `a_side_interface`, `z_side_device`, `z_side_interface`, `capacity_gbps`

**Optional columns:** `admin_state` (default: `PRODUCTION`), `turnup_jira_key`

## Admin States

| State | Meaning |
|-------|---------|
| `PRODUCTION` | Carrying live traffic — full monitoring active |
| `MAINTENANCE` | Scheduled work in progress |
| `DRAINED` | Traffic shifted off; circuit depopulated |
| `DISCONNECTED` | Physically decommissioned or cross-connect pulled |

The admin state is the Phase 2 state machine hook: automation scripts check this before pushing any router configuration changes.

## Integrations

### Jira (optional)
Set `JIRA_BASE_URL`, `JIRA_EMAIL`, and `JIRA_API_TOKEN` in `.env`.  
Used for: open ticket lookup per circuit, LOA attachment retrieval from the turnup ticket.

### Grafana / Prometheus (optional)
Set `GRAFANA_BASE_URL` and `GRAFANA_API_TOKEN` in `.env`.  
Used for: interface utilization percentage and link operational state via Prometheus SNMP metrics.

When neither integration is configured, the health endpoint returns deterministic mock data seeded by circuit ID — suitable for demos and development.

## Phase 2 Hooks

The following stubs are pre-architected and ready to implement:

- `JiraService.create_outage_ticket()` — auto-triage incident creation
- `PATCH /api/v1/circuits/{id}/admin-state` — state machine enforcement for automation scripts
- `GrafanaService.get_link_state()` — LACP/routing metric wiring (labels in `grafana_client.py`)
