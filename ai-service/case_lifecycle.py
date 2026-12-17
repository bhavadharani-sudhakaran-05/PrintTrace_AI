"""
Phase 3B: SQLite-backed Historical Case Lifecycle & Corrective-Action Feedback Repository
for PrintTrace AI.

Lifecycle stages:
  1. created             -> new defect case logged
  2. investigated        -> fresh rule-based RCA + KNN historical retrieval run
  3. action_recommended  -> corrective actions & (if eligible) trusted reuse suggested
  4. action_recorded     -> engineer records action_taken
  5. resolved / partially_resolved / unresolved -> outcome & feedback recorded

Trust promotion rule:
  - Only validated 'resolved' cases where worked=True AND safety_checks_completed=True
    become trusted solution references (is_trusted_reference = 1).
  - Unresolved, partially resolved, or unverified cases are NEVER promoted.
  - Existing Express tables (production_batches, defect_inspections, etc.) are preserved
    unchanged; additive lifecycle/feedback tables are created safely if absent.
"""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from history_matcher import SimilarityThresholds, investigate_with_historical_reuse

DEFAULT_DB_PATH = Path(__file__).resolve().parents[1] / "backend" / "data" / "printtrace.db"

ALLOWED_OUTCOMES = {"resolved", "partially_resolved", "unresolved"}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class HistoricalCaseRepository:
    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_lifecycle_tables()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_lifecycle_tables(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS historical_cases (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_code TEXT UNIQUE NOT NULL,
                    inspection_id INTEGER,
                    batch_code TEXT NOT NULL,
                    defect_type TEXT NOT NULL,
                    defect_detected INTEGER NOT NULL DEFAULT 1,
                    ink_type TEXT NOT NULL,
                    fabric_type TEXT NOT NULL,
                    ink_viscosity TEXT DEFAULT '',
                    temperature_c REAL,
                    curing_time_sec REAL,
                    printing_pressure_bar REAL,
                    mesh_count REAL,
                    ambient_humidity_pct REAL,
                    print_speed_m_min REAL,
                    confirmed_causes_json TEXT NOT NULL DEFAULT '[]',
                    possible_causes_json TEXT NOT NULL DEFAULT '[]',
                    recommended_actions_json TEXT NOT NULL DEFAULT '[]',
                    reused_reference_json TEXT,
                    action_taken TEXT DEFAULT '',
                    lifecycle_stage TEXT NOT NULL DEFAULT 'created',
                    outcome_status TEXT NOT NULL DEFAULT 'pending',
                    is_trusted_reference INTEGER NOT NULL DEFAULT 0,
                    safety_checks_completed INTEGER NOT NULL DEFAULT 0,
                    validated_by TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS action_feedback_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_id INTEGER NOT NULL REFERENCES historical_cases(id) ON DELETE CASCADE,
                    recommended_action TEXT NOT NULL,
                    action_taken TEXT NOT NULL,
                    worked INTEGER NOT NULL,
                    outcome_status TEXT NOT NULL,
                    engineer_name TEXT NOT NULL DEFAULT '',
                    notes TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );
                """
            )

    def create_case(self, batch_data: Dict[str, Any]) -> int:
        now = _utc_now_iso()
        case_code = str(batch_data.get("case_code") or f"CASE-{batch_data.get('batch_code', 'NEW')}")
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO historical_cases (
                    case_code, inspection_id, batch_code, defect_type, defect_detected,
                    ink_type, fabric_type, ink_viscosity, temperature_c, curing_time_sec,
                    printing_pressure_bar, mesh_count, ambient_humidity_pct, print_speed_m_min,
                    lifecycle_stage, outcome_status, is_trusted_reference, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'created', 'pending', 0, ?, ?)
                """,
                (
                    case_code,
                    batch_data.get("inspection_id"),
                    str(batch_data.get("batch_code") or case_code),
                    str(batch_data.get("defect_type") or "Cracking"),
                    1 if batch_data.get("defect_detected", True) else 0,
                    str(batch_data.get("ink_type") or ""),
                    str(batch_data.get("fabric_type") or ""),
                    str(batch_data.get("ink_viscosity") or ""),
                    batch_data.get("temperature_c"),
                    batch_data.get("curing_time_sec"),
                    batch_data.get("printing_pressure_bar"),
                    batch_data.get("mesh_count"),
                    batch_data.get("ambient_humidity_pct"),
                    batch_data.get("print_speed_m_min"),
                    now,
                    now,
                ),
            )
            assert cur.lastrowid is not None
            return int(cur.lastrowid)

    def list_historical_cases(self, exclude_case_id: Optional[int] = None) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM historical_cases
                WHERE (? IS NULL OR id != ?)
                ORDER BY created_at DESC, id DESC
                """,
                (exclude_case_id, exclude_case_id),
            ).fetchall()

            results = [self._row_to_dict(r) for r in rows]

            # Also include legacy resolved/open rows from production_batches + defect_inspections if present
            has_legacy = conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='defect_inspections'"
            ).fetchone()[0]
            if has_legacy:
                existing_batches = {r["batch_code"] for r in results}
                legacy_rows = conn.execute(
                    """
                    SELECT di.id AS inspection_id, pb.batch_code, di.defect_type, di.defect_detected,
                           pb.ink_type, pb.fabric_type, pb.ink_viscosity, pb.temperature_c,
                           pb.curing_time_sec, pb.printing_pressure_bar, pb.mesh_count,
                           pb.ambient_humidity_pct, pb.print_speed_m_min,
                           di.primary_action, di.status
                    FROM defect_inspections di
                    JOIN production_batches pb ON pb.id = di.batch_id
                    WHERE di.defect_detected = 1
                    ORDER BY di.analyzed_at DESC
                    """
                ).fetchall()
                for lr in legacy_rows:
                    d = dict(lr)
                    if d["batch_code"] in existing_batches:
                        continue
                    norm_status = str(d.get("status") or "").lower()
                    d["case_code"] = d["batch_code"]
                    d["outcome_status"] = "resolved" if norm_status == "resolved" else "pending"
                    d["is_trusted_reference"] = norm_status == "resolved"
                    d["action_taken"] = d.get("primary_action") or ""
                    results.append(d)

            return results

    def investigate_and_recommend(
        self,
        case_id: int,
        thresholds: Optional[SimilarityThresholds] = None,
    ) -> Dict[str, Any]:
        case = self.get_case(case_id)
        if not case:
            raise ValueError(f"Case id {case_id} not found")

        history = self.list_historical_cases(exclude_case_id=case_id)
        investigation_bundle = investigate_with_historical_reuse(case, history, thresholds=thresholds)

        fresh = investigation_bundle["fresh_investigation"]
        reused_ref = investigation_bundle["reused_solution_reference"]
        actions = list(fresh.get("corrective_actions", []))
        if reused_ref and reused_ref["suggested_reference_action"] not in actions:
            actions.insert(0, f"[Historical Ref {reused_ref['source_case_code']} ({reused_ref['similarity_pct']}%)] {reused_ref['suggested_reference_action']}")

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE historical_cases
                SET confirmed_causes_json = ?, possible_causes_json = ?,
                    recommended_actions_json = ?, reused_reference_json = ?,
                    lifecycle_stage = 'action_recommended', updated_at = ?
                WHERE id = ?
                """,
                (
                    json.dumps(fresh.get("confirmed_causes", [])),
                    json.dumps(fresh.get("possible_causes", [])),
                    json.dumps(actions),
                    json.dumps(reused_ref) if reused_ref else None,
                    _utc_now_iso(),
                    case_id,
                ),
            )

        return investigation_bundle

    def record_action_taken(self, case_id: int, action_taken: str) -> Dict[str, Any]:
        clean_action = action_taken.strip()
        if not clean_action:
            raise ValueError("action_taken must be non-empty")
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE historical_cases
                SET action_taken = ?, lifecycle_stage = 'action_recorded', updated_at = ?
                WHERE id = ?
                """,
                (clean_action, _utc_now_iso(), case_id),
            )
            if cur.rowcount == 0:
                raise ValueError(f"Case id {case_id} not found")
        updated = self.get_case(case_id)
        assert updated is not None
        return updated

    def record_outcome_feedback(
        self,
        case_id: int,
        outcome_status: str,
        worked: bool,
        engineer_name: str,
        safety_checks_completed: bool = True,
        notes: str = "",
    ) -> Dict[str, Any]:
        clean_outcome = outcome_status.strip().lower()
        if clean_outcome not in ALLOWED_OUTCOMES:
            raise ValueError(f"Invalid outcome_status '{outcome_status}'. Must be one of {sorted(ALLOWED_OUTCOMES)}")

        case = self.get_case(case_id)
        if not case:
            raise ValueError(f"Case id {case_id} not found")

        action_taken = case.get("action_taken") or ""
        if not action_taken:
            raise ValueError("Cannot record outcome before recording action_taken")

        recommended = (case.get("recommended_actions") or [""])[0]
        # Strict promotion rule: ONLY fully resolved + worked + safety verified becomes trusted
        is_trusted = 1 if (clean_outcome == "resolved" and worked and safety_checks_completed) else 0
        now = _utc_now_iso()

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE historical_cases
                SET outcome_status = ?, lifecycle_stage = ?, is_trusted_reference = ?,
                    safety_checks_completed = ?, validated_by = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    clean_outcome,
                    clean_outcome,
                    is_trusted,
                    1 if safety_checks_completed else 0,
                    engineer_name.strip(),
                    now,
                    case_id,
                ),
            )
            conn.execute(
                """
                INSERT INTO action_feedback_logs (
                    case_id, recommended_action, action_taken, worked,
                    outcome_status, engineer_name, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    case_id,
                    recommended,
                    action_taken,
                    1 if worked else 0,
                    clean_outcome,
                    engineer_name.strip(),
                    notes.strip(),
                    now,
                ),
            )

        updated = self.get_case(case_id)
        assert updated is not None
        return updated

    def get_feedback_analytics(self) -> Dict[str, Any]:
        with self._connect() as conn:
            total_feedback = conn.execute("SELECT COUNT(*) FROM action_feedback_logs").fetchone()[0]
            successful = conn.execute("SELECT COUNT(*) FROM action_feedback_logs WHERE worked = 1").fetchone()[0]
            unsuccessful_rows = conn.execute(
                """
                SELECT hc.defect_type, hc.ink_type, hc.fabric_type, afl.action_taken, afl.outcome_status, afl.notes
                FROM action_feedback_logs afl
                JOIN historical_cases hc ON hc.id = afl.case_id
                WHERE afl.worked = 0 OR afl.outcome_status != 'resolved'
                ORDER BY afl.created_at DESC
                """
            ).fetchall()
            recurring_defects = conn.execute(
                """
                SELECT defect_type, COUNT(*) AS count
                FROM historical_cases
                WHERE defect_detected = 1
                GROUP BY defect_type
                ORDER BY count DESC
                """
            ).fetchall()

        return {
            "total_feedback_entries": int(total_feedback),
            "successful_actions": int(successful),
            "unsuccessful_actions_count": len(unsuccessful_rows),
            "unsuccessful_actions": [dict(r) for r in unsuccessful_rows],
            "recurring_defects": [dict(r) for r in recurring_defects],
        }

    def get_case(self, case_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM historical_cases WHERE id = ?", (case_id,)).fetchone()
        return self._row_to_dict(row) if row else None

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        d["defect_detected"] = bool(d.get("defect_detected", 1))
        d["is_trusted_reference"] = bool(d.get("is_trusted_reference", 0))
        d["safety_checks_completed"] = bool(d.get("safety_checks_completed", 0))
        d["confirmed_causes"] = json.loads(d.pop("confirmed_causes_json", "[]") or "[]")
        d["possible_causes"] = json.loads(d.pop("possible_causes_json", "[]") or "[]")
        d["recommended_actions"] = json.loads(d.pop("recommended_actions_json", "[]") or "[]")
        raw_ref = d.pop("reused_reference_json", None)
        d["reused_reference"] = json.loads(raw_ref) if raw_ref else None
        return d
