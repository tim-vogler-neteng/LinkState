from sqlmodel import SQLModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum


class AdminState(str, Enum):
    PRODUCTION = "PRODUCTION"
    MAINTENANCE = "MAINTENANCE"
    DRAINED = "DRAINED"
    DISCONNECTED = "DISCONNECTED"


class Circuit(SQLModel, table=True):
    """Core Circuit Identity Record stored in the LSDB."""

    id: str = Field(primary_key=True)  # e.g., "CRCT-100G-PDX-SEA-01"
    provider: str  # e.g., "Lumen", "Arelion"
    circuit_id: str = Field(index=True)  # Provider's own circuit ID string
    a_side_device: str  # Hostname of A-side router
    a_side_interface: str  # e.g., "et-0/0/1"
    z_side_device: str  # Hostname of Z-side router
    z_side_interface: str
    capacity_gbps: int  # e.g., 100
    turnup_jira_key: str  # e.g., "NETOPS-4321"
    admin_state: AdminState = AdminState.PRODUCTION
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
