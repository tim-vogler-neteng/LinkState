import asyncio
import hashlib
import random
from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.database import get_session
from app.models import AdminState, Circuit
from app.schemas.circuit import (
    CircuitAdminStateUpdate,
    CircuitCreate,
    CircuitRead,
    ComponentHealth,
    HolisticHealth,
)
from app.services.grafana_client import GrafanaService
from app.services.jira_client import JiraService

router = APIRouter()


def _mock_health(circuit: Circuit) -> HolisticHealth:
    """
    Generates deterministic mock health for demo purposes when
    Jira/Grafana are not configured. Seeded by circuit ID so the
    same circuit always returns the same simulated state.
    """
    seed = int(hashlib.md5(circuit.id.encode()).hexdigest()[:8], 16)
    rng = random.Random(seed)

    if circuit.admin_state == AdminState.DISCONNECTED:
        return HolisticHealth(
            circuit_id=circuit.id,
            overall_health="RED",
            link_state=ComponentHealth(status="DOWN", details="Physical layer disconnected"),
            lacp_state=ComponentHealth(status="DOWN", details="LACP PDUs not received"),
            routing_state=ComponentHealth(status="DOWN", details="BGP session torn down"),
            capacity_utilization=0.0,
            active_tickets=["NETOPS-9001"],
        )

    if circuit.admin_state == AdminState.DRAINED:
        return HolisticHealth(
            circuit_id=circuit.id,
            overall_health="YELLOW",
            link_state=ComponentHealth(status="UP", details="Interface up — traffic drained"),
            lacp_state=ComponentHealth(status="UP", details="LACP bundle nominal"),
            routing_state=ComponentHealth(status="DEGRADED", details="Prefixes withdrawn — maintenance drain active"),
            capacity_utilization=0.0,
            active_tickets=["NETOPS-8200"],
        )

    if circuit.admin_state == AdminState.MAINTENANCE:
        util = round(rng.uniform(0.5, 5.0), 1)
        return HolisticHealth(
            circuit_id=circuit.id,
            overall_health="YELLOW",
            link_state=ComponentHealth(status="UP", details="Interface up"),
            lacp_state=ComponentHealth(status="DEGRADED", details="LACP operational member count degraded (1/2)"),
            routing_state=ComponentHealth(status="UP", details=f"BGP active — {rng.randint(1200, 6500)} prefixes"),
            capacity_utilization=util,
            active_tickets=["NETOPS-7750"],
        )

    # PRODUCTION — mostly green with occasional yellow/red for demo variety
    roll = rng.random()
    util = round(rng.uniform(15.0, 78.0), 1)

    if roll < 0.75:
        return HolisticHealth(
            circuit_id=circuit.id,
            overall_health="GREEN",
            link_state=ComponentHealth(status="UP", details="Interface operational"),
            lacp_state=ComponentHealth(status="UP", details="LACP bundle nominal — all members active"),
            routing_state=ComponentHealth(
                status="UP",
                details=f"BGP session established ({rng.randint(10, 90)}d uptime) — {rng.randint(2000, 8000)} prefixes",
            ),
            capacity_utilization=util,
            active_tickets=[],
        )
    elif roll < 0.9:
        return HolisticHealth(
            circuit_id=circuit.id,
            overall_health="YELLOW",
            link_state=ComponentHealth(status="UP", details="Interface operational"),
            lacp_state=ComponentHealth(
                status="DEGRADED", details="LACP member et-0/0/3 not collecting/distributing"
            ),
            routing_state=ComponentHealth(
                status="UP", details=f"BGP session active — {rng.randint(2000, 8000)} prefixes"
            ),
            capacity_utilization=util,
            active_tickets=["NETOPS-5512"],
        )
    else:
        return HolisticHealth(
            circuit_id=circuit.id,
            overall_health="RED",
            link_state=ComponentHealth(status="DOWN", details="Link loss detected — carrier absent"),
            lacp_state=ComponentHealth(status="DOWN", details="LACP bundle down — no active members"),
            routing_state=ComponentHealth(status="DOWN", details="BGP session dropped — hold timer expired"),
            capacity_utilization=0.0,
            active_tickets=["NETOPS-6633", "NETOPS-6640"],
        )


@router.get("", response_model=List[CircuitRead])
async def get_all_circuits(
    page: int = 1,
    limit: int = 50,
    session: Session = Depends(get_session),
):
    """Paginated circuit inventory for the Link View grid."""
    offset = (page - 1) * limit
    circuits = session.exec(select(Circuit).offset(offset).limit(limit)).all()
    return circuits


@router.post("/", response_model=CircuitRead, status_code=201)
async def create_circuit(
    payload: CircuitCreate,
    session: Session = Depends(get_session),
):
    """Add a new circuit to the LSDB."""
    existing = session.get(Circuit, payload.id)
    if existing:
        raise HTTPException(status_code=409, detail=f"Circuit {payload.id} already exists")
    circuit = Circuit(**payload.model_dump())
    session.add(circuit)
    session.commit()
    session.refresh(circuit)
    return circuit


@router.get("/{circuit_id}/health", response_model=HolisticHealth)
async def get_circuit_holistic_health(
    circuit_id: str,
    session: Session = Depends(get_session),
):
    """
    On-click drill-down. Collates live state from:
      1. Grafana/Prometheus (link state + capacity utilization)
      2. Jira (open tickets + LOA attachment)
    Falls back to deterministic mock data when integrations are not configured.
    """
    circuit = session.get(Circuit, circuit_id)
    if not circuit:
        raise HTTPException(status_code=404, detail=f"Circuit {circuit_id} not found")

    jira = JiraService()
    grafana = GrafanaService()

    if not jira._configured and not grafana._configured:
        return _mock_health(circuit)

    # Parallel fetch from Jira and Grafana
    tickets_task = jira.get_open_tickets_for_circuit(circuit.id)
    loa_task = jira.get_loa_attachment_url(circuit.turnup_jira_key)
    link_a_task = grafana.get_link_state(circuit.a_side_device, circuit.a_side_interface)
    link_z_task = grafana.get_link_state(circuit.z_side_device, circuit.z_side_interface)
    util_task = grafana.get_interface_utilization(circuit.a_side_device, circuit.a_side_interface)

    tickets, loa_url, link_a, link_z, utilization = await asyncio.gather(
        tickets_task, loa_task, link_a_task, link_z_task, util_task
    )

    # Derive overall link state from both sides
    if link_a["status"] == "UP" and link_z["status"] == "UP":
        link_state = ComponentHealth(status="UP", details="Both endpoints operational")
    elif link_a["status"] == "DOWN" or link_z["status"] == "DOWN":
        link_state = ComponentHealth(
            status="DOWN",
            details=f"A-side: {link_a['details']} | Z-side: {link_z['details']}",
        )
    else:
        link_state = ComponentHealth(
            status="DEGRADED" if "DEGRADED" in (link_a["status"], link_z["status"]) else "UNKNOWN",
            details=f"A-side: {link_a['details']} | Z-side: {link_z['details']}",
        )

    # LACP and routing not yet sourced from Grafana — placeholder for Phase 2
    lacp_state = ComponentHealth(status="UNKNOWN", details="LACP metrics not yet wired")
    routing_state = ComponentHealth(status="UNKNOWN", details="Routing metrics not yet wired")

    statuses = {link_state.status, lacp_state.status, routing_state.status}
    if "DOWN" in statuses:
        overall = "RED"
    elif "DEGRADED" in statuses or "UNKNOWN" in statuses:
        overall = "YELLOW"
    else:
        overall = "GREEN"

    return HolisticHealth(
        circuit_id=circuit.id,
        overall_health=overall,
        link_state=link_state,
        lacp_state=lacp_state,
        routing_state=routing_state,
        capacity_utilization=utilization,
        active_tickets=tickets,
        loa_url=loa_url,
    )


@router.patch("/{circuit_id}/admin-state", response_model=CircuitRead)
async def update_admin_state(
    circuit_id: str,
    payload: CircuitAdminStateUpdate,
    session: Session = Depends(get_session),
):
    """
    State machine transition endpoint. Guards Phase 2 automation:
    scripts can refuse to push configs unless the DB state is correct.
    """
    circuit = session.get(Circuit, circuit_id)
    if not circuit:
        raise HTTPException(status_code=404, detail=f"Circuit {circuit_id} not found")
    circuit.admin_state = payload.admin_state
    circuit.updated_at = datetime.utcnow()
    session.add(circuit)
    session.commit()
    session.refresh(circuit)
    return circuit
