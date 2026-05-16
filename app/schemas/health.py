from pydantic import BaseModel
from typing import List
from app.models import AdminState


class IncidentRecord(BaseModel):
    """Minimal shape optimized for the Maintenance / To-Do quick-triage view."""

    circuit_id: str
    provider: str
    a_side_device: str
    z_side_device: str
    capacity_gbps: int
    admin_state: AdminState
    overall_health: str  # "RED" or "YELLOW"
    failing_components: List[str]  # Component names that are non-UP
    failure_details: List[str]  # Raw failure strings for hover tooltip
    active_jira_tickets: List[str]
    turnup_jira_key: str
