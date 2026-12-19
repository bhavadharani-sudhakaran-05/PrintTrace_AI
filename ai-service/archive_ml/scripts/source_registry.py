"""
Phase 6A — Dataset Source Tracking System for PrintTrace AI.

Tracks provenance, capture device, permission/licence, and approval status for
every acquisition source before images can enter the training annotation workflow.
"""

import csv
from pathlib import Path
from typing import Dict, List, Optional

SOURCE_CSV_COLUMNS = [
    "source_id",
    "source_name",
    "source_type",
    "capture_location",
    "licence_or_permission",
    "camera_device",
    "collector_name",
    "collection_date",
    "status",
    "notes",
]

ALLOWED_SOURCE_TYPES = {
    "factory_camera",
    "qc_inspection_booth",
    "supplier_swatch_capture",
    "licensed_academic_archive",
    "controlled_lab_print",
}

ALLOWED_SOURCE_STATUSES = {"approved", "pending_review", "rejected"}


class SourceRegistry:
    def __init__(self, sources_csv: Path):
        self.sources_csv = Path(sources_csv)
        self._ensure_file()

    def _ensure_file(self) -> None:
        if not self.sources_csv.exists():
            self.sources_csv.parent.mkdir(parents=True, exist_ok=True)
            with self.sources_csv.open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=SOURCE_CSV_COLUMNS)
                writer.writeheader()

    def list_sources(self) -> Dict[str, dict]:
        rows: Dict[str, dict] = {}
        with self.sources_csv.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames or list(reader.fieldnames) != SOURCE_CSV_COLUMNS:
                raise ValueError(
                    f"sources.csv header mismatch. Expected {SOURCE_CSV_COLUMNS}, got {reader.fieldnames}"
                )
            for row in reader:
                sid = (row.get("source_id") or "").strip()
                if sid:
                    rows[sid] = {k: (row.get(k) or "").strip() for k in SOURCE_CSV_COLUMNS}
        return rows

    def register_source(
        self,
        source_id: str,
        source_name: str,
        source_type: str,
        capture_location: str,
        licence_or_permission: str,
        camera_device: str,
        collector_name: str,
        collection_date: str,
        status: str = "pending_review",
        notes: str = "",
    ) -> dict:
        clean_id = source_id.strip()
        if not clean_id:
            raise ValueError("source_id is required")
        if source_type not in ALLOWED_SOURCE_TYPES:
            raise ValueError(f"Invalid source_type '{source_type}'. Allowed: {sorted(ALLOWED_SOURCE_TYPES)}")
        if status not in ALLOWED_SOURCE_STATUSES:
            raise ValueError(f"Invalid status '{status}'. Allowed: {sorted(ALLOWED_SOURCE_STATUSES)}")
        if not licence_or_permission.strip():
            raise ValueError("licence_or_permission is required for source traceability")

        existing = self.list_sources()
        if clean_id in existing:
            raise ValueError(f"source_id '{clean_id}' already exists")

        record = {
            "source_id": clean_id,
            "source_name": source_name.strip(),
            "source_type": source_type,
            "capture_location": capture_location.strip(),
            "licence_or_permission": licence_or_permission.strip(),
            "camera_device": camera_device.strip(),
            "collector_name": collector_name.strip(),
            "collection_date": collection_date.strip(),
            "status": status,
            "notes": notes.strip(),
        }
        existing[clean_id] = record
        self._write_all(list(existing.values()))
        return record

    def set_source_status(self, source_id: str, status: str) -> dict:
        if status not in ALLOWED_SOURCE_STATUSES:
            raise ValueError(f"Invalid status '{status}'. Allowed: {sorted(ALLOWED_SOURCE_STATUSES)}")
        existing = self.list_sources()
        if source_id not in existing:
            raise ValueError(f"source_id '{source_id}' not found")
        existing[source_id]["status"] = status
        self._write_all(list(existing.values()))
        return existing[source_id]

    def get_approved_source(self, source_id: str) -> Optional[dict]:
        sources = self.list_sources()
        rec = sources.get(source_id)
        if rec and rec["status"] == "approved":
            return rec
        return None

    def _write_all(self, rows: List[dict]) -> None:
        with self.sources_csv.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=SOURCE_CSV_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
