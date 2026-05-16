import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select

from app.database import create_db_and_tables, get_session
from app.models import Circuit
from app.api.v1 import circuits as circuits_router
from app.api.v1 import operations as operations_router
from app.api.v1.circuits import _mock_health

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

templates = Jinja2Templates(directory="app/templates")


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    logger.info("LinkState LSDB initialized")
    yield


app = FastAPI(
    title="LinkState",
    description="Network Circuit Management & Holistic Health Platform",
    version="0.1.0",
    lifespan=lifespan,
    redirect_slashes=False,
)

# --- API Routes ---
app.include_router(circuits_router.router, prefix="/api/v1/circuits", tags=["circuits"])
app.include_router(operations_router.router, prefix="/api/v1/operations", tags=["operations"])


# --- Template Routes ---

@app.get("/", response_class=HTMLResponse)
async def link_view(request: Request, session: Session = Depends(get_session)):
    circuits = session.exec(select(Circuit)).all()
    circuit_rows = []
    for c in circuits:
        health = _mock_health(c)
        circuit_rows.append({"circuit": c, "overall_health": health.overall_health})
    return templates.TemplateResponse(
        request, "circuits.html", {"circuit_rows": circuit_rows}
    )


@app.get("/operations", response_class=HTMLResponse)
async def operations_view(request: Request):
    return templates.TemplateResponse(request, "operations.html")


@app.get("/circuits/{circuit_id}/detail", response_class=HTMLResponse)
async def circuit_detail_panel(
    circuit_id: str,
    request: Request,
    session: Session = Depends(get_session),
):
    """HTMX target — returns the slide-over panel HTML fragment."""
    circuit = session.get(Circuit, circuit_id)
    if not circuit:
        raise HTTPException(status_code=404, detail="Circuit not found")
    health = _mock_health(circuit)
    return templates.TemplateResponse(
        request, "partials/circuit_detail.html", {"circuit": circuit, "health": health}
    )


@app.get("/health")
async def app_health(session: Session = Depends(get_session)):
    """Application health check — verifies DB connectivity."""
    circuit_count = len(session.exec(select(Circuit)).all())
    return {"status": "ok", "circuits_in_db": circuit_count}
