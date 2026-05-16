"""
Import circuits into the LSDB from a CSV file.

Usage:
    python scripts/import_circuits.py circuits.csv
    python scripts/import_circuits.py circuits.csv --dry-run
    python scripts/import_circuits.py circuits.csv --overwrite

See scripts/import_circuits.csv.example for the expected format.
"""
import argparse
import csv
import sys
import os
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlmodel import Session
from app.database import create_db_and_tables, engine
from app.models import AdminState, Circuit

REQUIRED_COLUMNS = {
    "id",
    "provider",
    "circuit_id",
    "a_side_device",
    "a_side_interface",
    "z_side_device",
    "z_side_interface",
    "capacity_gbps",
}

VALID_ADMIN_STATES = {s.value for s in AdminState}


def parse_row(row: dict, line_num: int) -> Circuit | None:
    """Validates a CSV row and returns a Circuit, or prints an error and returns None."""
    errors = []

    missing = REQUIRED_COLUMNS - set(k for k, v in row.items() if v.strip())
    if missing:
        errors.append(f"missing required columns: {', '.join(sorted(missing))}")

    capacity_gbps = None
    if row.get("capacity_gbps", "").strip():
        try:
            capacity_gbps = int(row["capacity_gbps"].strip())
            if capacity_gbps <= 0:
                errors.append("capacity_gbps must be a positive integer")
        except ValueError:
            errors.append(f"capacity_gbps must be an integer, got '{row['capacity_gbps']}'")

    admin_state_raw = row.get("admin_state", "").strip().upper() or "PRODUCTION"
    if admin_state_raw not in VALID_ADMIN_STATES:
        errors.append(f"admin_state '{admin_state_raw}' must be one of: {', '.join(sorted(VALID_ADMIN_STATES))}")

    if errors:
        print(f"  [line {line_num}] SKIP  {row.get('id', '?')} — {'; '.join(errors)}")
        return None

    return Circuit(
        id=row["id"].strip(),
        provider=row["provider"].strip(),
        circuit_id=row["circuit_id"].strip(),
        a_side_device=row["a_side_device"].strip(),
        a_side_interface=row["a_side_interface"].strip(),
        z_side_device=row["z_side_device"].strip(),
        z_side_interface=row["z_side_interface"].strip(),
        capacity_gbps=capacity_gbps,
        admin_state=AdminState(admin_state_raw),
        turnup_jira_key=row.get("turnup_jira_key", "").strip(),
    )


def run(csv_path: Path, dry_run: bool, overwrite: bool) -> None:
    create_db_and_tables()

    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)

        if not reader.fieldnames:
            print("Error: CSV file is empty or has no header row.")
            sys.exit(1)

        fieldnames = {f.strip().lower() for f in reader.fieldnames}
        missing_headers = REQUIRED_COLUMNS - fieldnames
        if missing_headers:
            print(f"Error: CSV is missing required columns: {', '.join(sorted(missing_headers))}")
            print(f"  Found columns: {', '.join(sorted(fieldnames))}")
            sys.exit(1)

        rows = list(reader)

    print(f"{'[DRY RUN] ' if dry_run else ''}Importing from {csv_path} — {len(rows)} row(s)\n")

    circuits = []
    for i, row in enumerate(rows, start=2):  # line 1 is the header
        circuit = parse_row({k.strip().lower(): v for k, v in row.items()}, i)
        if circuit:
            circuits.append(circuit)

    if not circuits:
        print("\nNo valid rows to import.")
        return

    added = updated = skipped = 0

    with Session(engine) as session:
        for circuit in circuits:
            existing = session.get(Circuit, circuit.id)

            if existing:
                if not overwrite:
                    print(f"  skip    {circuit.id} (already exists — use --overwrite to update)")
                    skipped += 1
                    continue
                # Update all fields on the existing record
                for field in ("provider", "circuit_id", "a_side_device", "a_side_interface",
                              "z_side_device", "z_side_interface", "capacity_gbps",
                              "admin_state", "turnup_jira_key"):
                    setattr(existing, field, getattr(circuit, field))
                existing.updated_at = datetime.utcnow()
                if not dry_run:
                    session.add(existing)
                print(f"  update  {circuit.id}")
                updated += 1
            else:
                if not dry_run:
                    session.add(circuit)
                print(f"  add     {circuit.id}")
                added += 1

        if not dry_run:
            session.commit()

    print(f"\n{'[DRY RUN] ' if dry_run else ''}Done — {added} added, {updated} updated, {skipped} skipped.")
    if dry_run:
        print("No changes written. Remove --dry-run to commit.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Import circuits into the LinkState LSDB from a CSV file.")
    parser.add_argument("csv_file", help="Path to the CSV file")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and preview changes without writing to the database",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Update existing circuits if the ID already exists (default: skip)",
    )
    args = parser.parse_args()

    csv_path = Path(args.csv_file)
    if not csv_path.exists():
        print(f"Error: file not found: {csv_path}")
        sys.exit(1)

    run(csv_path, dry_run=args.dry_run, overwrite=args.overwrite)


if __name__ == "__main__":
    main()
