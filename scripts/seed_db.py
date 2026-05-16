"""Populate the LSDB with a realistic sample circuit topology."""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlmodel import Session
from app.database import create_db_and_tables, engine
from app.models import Circuit, AdminState

SEED_CIRCUITS = [
    Circuit(
        id="CRCT-100G-PDX-SEA-01",
        provider="Lumen",
        circuit_id="LUMN-WAN-PDX-SEA-19847",
        a_side_device="cr1.pdx.example.net",
        a_side_interface="et-0/0/1",
        z_side_device="cr2.sea.example.net",
        z_side_interface="et-0/0/1",
        capacity_gbps=100,
        turnup_jira_key="NETOPS-4321",
        admin_state=AdminState.PRODUCTION,
    ),
    Circuit(
        id="CRCT-100G-SEA-SFO-01",
        provider="Arelion",
        circuit_id="AREL-IP-SEA-SFO-00342",
        a_side_device="cr2.sea.example.net",
        a_side_interface="et-0/0/3",
        z_side_device="cr3.sfo.example.net",
        z_side_interface="et-0/0/2",
        capacity_gbps=100,
        turnup_jira_key="NETOPS-4455",
        admin_state=AdminState.PRODUCTION,
    ),
    Circuit(
        id="CRCT-100G-SFO-LAX-01",
        provider="Zayo",
        circuit_id="ZAYO-WAN-SFO-LAX-77121",
        a_side_device="cr3.sfo.example.net",
        a_side_interface="et-0/0/4",
        z_side_device="cr4.lax.example.net",
        z_side_interface="et-0/0/0",
        capacity_gbps=100,
        turnup_jira_key="NETOPS-4802",
        admin_state=AdminState.MAINTENANCE,
    ),
    Circuit(
        id="CRCT-400G-PDX-SEA-02",
        provider="Lumen",
        circuit_id="LUMN-WAN-PDX-SEA-22001",
        a_side_device="cr1.pdx.example.net",
        a_side_interface="et-0/0/2",
        z_side_device="cr2.sea.example.net",
        z_side_interface="et-0/0/2",
        capacity_gbps=400,
        turnup_jira_key="NETOPS-5100",
        admin_state=AdminState.PRODUCTION,
    ),
    Circuit(
        id="CRCT-100G-SEA-DEN-01",
        provider="Cogent",
        circuit_id="COLT-WAN-SEA-DEN-00988",
        a_side_device="cr2.sea.example.net",
        a_side_interface="et-0/0/5",
        z_side_device="cr5.den.example.net",
        z_side_interface="et-0/0/1",
        capacity_gbps=100,
        turnup_jira_key="NETOPS-5215",
        admin_state=AdminState.DRAINED,
    ),
    Circuit(
        id="CRCT-100G-LAX-DFW-01",
        provider="Zayo",
        circuit_id="ZAYO-WAN-LAX-DFW-55632",
        a_side_device="cr4.lax.example.net",
        a_side_interface="et-0/0/1",
        z_side_device="cr6.dfw.example.net",
        z_side_interface="et-0/0/3",
        capacity_gbps=100,
        turnup_jira_key="NETOPS-5380",
        admin_state=AdminState.PRODUCTION,
    ),
    Circuit(
        id="CRCT-10G-DEN-CHI-01",
        provider="Lumen",
        circuit_id="LUMN-WAN-DEN-CHI-09910",
        a_side_device="cr5.den.example.net",
        a_side_interface="et-0/0/2",
        z_side_device="cr7.chi.example.net",
        z_side_interface="et-0/0/0",
        capacity_gbps=10,
        turnup_jira_key="NETOPS-3100",
        admin_state=AdminState.PRODUCTION,
    ),
    Circuit(
        id="CRCT-100G-CHI-NYC-01",
        provider="Arelion",
        circuit_id="AREL-IP-CHI-NYC-00891",
        a_side_device="cr7.chi.example.net",
        a_side_interface="et-0/0/1",
        z_side_device="cr8.nyc.example.net",
        z_side_interface="et-0/0/2",
        capacity_gbps=100,
        turnup_jira_key="NETOPS-2987",
        admin_state=AdminState.DISCONNECTED,
    ),
    Circuit(
        id="CRCT-100G-NYC-ATL-01",
        provider="Cogent",
        circuit_id="COLT-WAN-NYC-ATL-44201",
        a_side_device="cr8.nyc.example.net",
        a_side_interface="et-0/0/3",
        z_side_device="cr9.atl.example.net",
        z_side_interface="et-0/0/0",
        capacity_gbps=100,
        turnup_jira_key="NETOPS-6001",
        admin_state=AdminState.PRODUCTION,
    ),
    Circuit(
        id="CRCT-400G-SEA-PDX-03",
        provider="Arelion",
        circuit_id="AREL-IP-SEA-PDX-00510",
        a_side_device="cr2.sea.example.net",
        a_side_interface="et-0/0/6",
        z_side_device="cr1.pdx.example.net",
        z_side_interface="et-0/0/3",
        capacity_gbps=400,
        turnup_jira_key="NETOPS-6620",
        admin_state=AdminState.PRODUCTION,
    ),
]


def seed() -> None:
    create_db_and_tables()
    with Session(engine) as session:
        added = 0
        for circuit in SEED_CIRCUITS:
            existing = session.get(Circuit, circuit.id)
            if existing:
                print(f"  skip  {circuit.id} (already exists)")
                continue
            session.add(circuit)
            added += 1
            print(f"  add   {circuit.id}")
        session.commit()
    print(f"\nDone — {added} circuit(s) added to LSDB.")


if __name__ == "__main__":
    seed()
