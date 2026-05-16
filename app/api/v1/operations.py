from typing import List

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from app.database import get_session
from app.models import AdminState, Circuit
from app.api.v1.circuits import _mock_health
from app.schemas.health import IncidentRecord
from app.services.jira_client import JiraService

router = APIRouter()


@router.get("/incidents", response_model=List[IncidentRecord])  # noqa: E501
async def get_active_incidents(session: Session = Depends(get_session)):
    """
    Scans the topology for circuits that are non-GREEN.
    Returns incident records for the Maintenance / To-Do dashboard.
    Uses cached mock health for POC; replace with live health cache in Phase 2.
    """
    circuits = session.exec(select(Circuit)).all()
    jira = JiraService()
    incidents: List[IncidentRecord] = []

    for circuit in circuits:
        health = _mock_health(circuit)

        if health.overall_health == "GREEN":
            continue

        failing_components = []
        failure_details = []

        for name, component in [
            ("Link State", health.link_state),
            ("LACP State", health.lacp_state),
            ("Routing State", health.routing_state),
        ]:
            if component.status not in ("UP", "UNKNOWN"):
                failing_components.append(name)
                if component.details:
                    failure_details.append(f"{name}: {component.details}")

        tickets = health.active_tickets
        if jira._configured:
            tickets = await jira.get_open_tickets_for_circuit(circuit.id)

        incidents.append(
            IncidentRecord(
                circuit_id=circuit.id,
                provider=circuit.provider,
                a_side_device=circuit.a_side_device,
                z_side_device=circuit.z_side_device,
                capacity_gbps=circuit.capacity_gbps,
                admin_state=circuit.admin_state,
                overall_health=health.overall_health,
                failing_components=failing_components,
                failure_details=failure_details,
                active_jira_tickets=tickets,
                turnup_jira_key=circuit.turnup_jira_key,
            )
        )

    # Sort: RED first, then YELLOW
    incidents.sort(key=lambda i: (0 if i.overall_health == "RED" else 1))
    return incidents
