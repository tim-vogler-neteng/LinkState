from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from app.models import AdminState


class CircuitRead(BaseModel):
    id: str
    provider: str
    circuit_id: str
    a_side_device: str
    a_side_interface: str
    z_side_device: str
    z_side_interface: str
    capacity_gbps: int
    turnup_jira_key: str
    admin_state: AdminState
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CircuitCreate(BaseModel):
    id: str
    provider: str
    circuit_id: str
    a_side_device: str
    a_side_interface: str
    z_side_device: str
    z_side_interface: str
    capacity_gbps: int
    turnup_jira_key: str
    admin_state: AdminState = AdminState.PRODUCTION


class CircuitAdminStateUpdate(BaseModel):
    admin_state: AdminState


class ComponentHealth(BaseModel):
    status: str  # "UP", "DOWN", "DEGRADED", "UNKNOWN"
    details: Optional[str] = None


class HolisticHealth(BaseModel):
    circuit_id: str
    overall_health: str  # "GREEN", "YELLOW", "RED", "UNKNOWN"
    link_state: ComponentHealth
    lacp_state: ComponentHealth
    routing_state: ComponentHealth
    capacity_utilization: Optional[float] = None  # Percentage from Grafana
    active_tickets: List[str] = []
    loa_url: Optional[str] = None
