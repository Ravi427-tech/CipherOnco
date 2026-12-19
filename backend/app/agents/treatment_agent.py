import uuid
from typing import Dict, Any, Optional
from backend.app.db.database import get_connection

class TreatmentPlanningAgent:
    """
    Creates a blank clinician-authored plan draft; it does not recommend treatment.
    """
    def __init__(self):
        self.name = "Clinician Plan Draft Agent"

    def generate_plan(self, patient_id: str) -> Dict[str, Any]:
        treatment_id = f"TRT-{uuid.uuid4().hex[:12].upper()}"
        conn = get_connection()
        try:
            conn.execute("""
                INSERT INTO treatments (
                    treatment_id, patient_id, plan_type, technique, total_dose_gy,
                        fractions, schedule, intent, status, doctor_notes, patient_instructions, updated_at
                ) VALUES (?, ?, ?, '', NULL, NULL, NULL, NULL, 'Pending Review',
                        'Blank draft only. No AI treatment recommendation was generated.', '',
                        CURRENT_TIMESTAMP)
            """, (treatment_id, patient_id, "Clinician-authored plan draft"))
            conn.commit()
            row = conn.execute(
                "SELECT * FROM treatments WHERE treatment_id = ?",
                (treatment_id,)
            ).fetchone()
            if row is None:
                raise RuntimeError("Unable to create the clinician plan draft.")
            return dict(row)
        finally:
            conn.close()

    def save_plan_draft(self, treatment_id: str, plan: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        conn = get_connection()
        try:
            if conn.execute(
                "SELECT 1 FROM treatments WHERE treatment_id = ?",
                (treatment_id,),
            ).fetchone() is None:
                return None
            cursor = conn.execute("""
                UPDATE treatments SET
                    plan_type = ?, technique = ?, total_dose_gy = ?, fractions = ?,
                    schedule = ?, intent = ?, doctor_notes = ?, patient_instructions = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE treatment_id = ?
            """, (
                plan["plan_type"], plan["technique"] or "", plan["total_dose_gy"], plan["fractions"],
                plan["schedule"], plan["intent"], plan["doctor_notes"],
                plan["patient_instructions"], treatment_id
            ))
            if cursor.rowcount != 1:
                return None
            conn.commit()
            row = conn.execute(
                "SELECT * FROM treatments WHERE treatment_id = ?",
                (treatment_id,)
            ).fetchone()
            return dict(row)
        finally:
            conn.close()

    def update_plan_status(self, treatment_id: str, new_status: str, doctor_notes: str = "") -> bool:
        """Doctor action: Approve, Modify, or Reject."""
        if new_status not in {"Approved", "Modified", "Rejected"}:
            raise ValueError("Plan status must be Approved, Modified, or Rejected.")
        conn = get_connection()
        try:
            cursor = conn.cursor()
            row = cursor.execute(
                "SELECT technique, total_dose_gy, fractions, schedule, intent FROM treatments WHERE treatment_id = ?",
                (treatment_id,)
            ).fetchone()
            if row is None:
                return False
            if new_status == "Approved" and (
                not row["technique"] or not row["total_dose_gy"] or not row["fractions"]
                or not row["schedule"] or not row["intent"]
            ):
                raise ValueError("Complete the clinician-authored plan fields before approving.")

            cursor.execute("""
                UPDATE treatments
                SET status = ?, doctor_notes = ?, updated_at = CURRENT_TIMESTAMP
                WHERE treatment_id = ?
            """, (new_status, doctor_notes, treatment_id))
            conn.commit()
            return cursor.rowcount == 1
        finally:
            conn.close()

    def get_patient_treatment(self, patient_id: str, *, approved_only: bool = False) -> Dict[str, Any]:
        conn = get_connection()
        try:
            if approved_only:
                row = conn.execute(
                    """
                    SELECT * FROM treatments
                    WHERE patient_id = ? AND status IN ('Approved', 'Modified')
                    ORDER BY updated_at DESC LIMIT 1
                    """,
                    (patient_id,),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT * FROM treatments WHERE patient_id = ? ORDER BY updated_at DESC LIMIT 1",
                    (patient_id,),
                ).fetchone()
            return dict(row) if row else {}
        finally:
            conn.close()

treatment_agent = TreatmentPlanningAgent()
