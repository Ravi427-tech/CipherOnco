from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import uuid
from backend.app.db.database import get_connection, DATABASE_ERRORS
from backend.app.agents.patient_care_agent import patient_care_agent
from backend.app.core.auth import get_current_account, require_patient_access, require_patient_session, require_roles

router = APIRouter(
    prefix="/symptoms",
    tags=["Symptom Triage & Daily Care"],
    dependencies=[Depends(get_current_account)],
)

class LogSymptomRequest(BaseModel):
    patient_id: str
    symptom_name: str
    severity_scale: int
    notes: Optional[str] = ""

@router.get("/alerts/all")
async def list_doctor_alerts(account: Dict[str, Any] = Depends(require_roles("doctor"))):
    """Retrieve high-priority doctor triage alerts."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT s.*, p.full_name as patient_name, p.age, p.gender 
        FROM symptoms s
        JOIN patients p ON s.patient_id = p.patient_id
        WHERE (s.alert_doctor = 1 OR s.severity_scale >= 7)
          AND s.reviewed_at IS NULL
        ORDER BY s.log_date DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

@router.post("/alerts/{symptom_id}/review")
async def review_symptom_alert(
    symptom_id: str,
    account: Dict[str, Any] = Depends(require_roles("doctor")),
):
    """Record that a doctor reviewed a patient-reported symptom flag."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT patient_id FROM symptoms WHERE symptom_id = ? AND reviewed_at IS NULL",
            (symptom_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Open symptom report not found.")
        conn.execute(
            "UPDATE symptoms SET reviewed_at = CURRENT_TIMESTAMP, reviewed_by = ? WHERE symptom_id = ?",
            (account["sub"], symptom_id),
        )
        conn.execute(
            """
            INSERT INTO audit_logs (log_id, actor, role, action, resource, patient_id, status, details)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"AUD-{uuid.uuid4().hex[:12].upper()}",
                account["sub"],
                account["role"],
                "REVIEW_SYMPTOM_REPORT",
                symptom_id,
                row["patient_id"],
                "SUCCESS",
                "Doctor marked a patient-reported symptom flag as reviewed.",
            ),
        )
        conn.commit()
    except HTTPException:
        raise
    except DATABASE_ERRORS as error:
        conn.rollback()
        raise HTTPException(status_code=500, detail="Could not record symptom review.") from error
    finally:
        conn.close()
    return {"symptom_id": symptom_id, "reviewed": True}

@router.get("/{patient_id}")
async def get_patient_symptoms(patient_id: str, account: Dict[str, Any] = Depends(get_current_account)):
    """Retrieve logged symptoms for a given patient."""
    require_patient_access(patient_id, account)
    return patient_care_agent.get_patient_symptoms(patient_id)

@router.get("/care-plan/{patient_id}")
async def get_care_plan(patient_id: str, account: Dict[str, Any] = Depends(get_current_account)):
    """Generate daily care routine tasks (Morning, Afternoon, Evening)."""
    require_patient_access(patient_id, account)
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT diagnosis_history, full_name FROM patients WHERE patient_id = ?", (patient_id,))
    row = cursor.fetchone()
    conn.close()
    
    diagnosis = row["diagnosis_history"] if row else "General Oncology"
    patient_name = row["full_name"] if row else "Patient"
    
    return patient_care_agent.generate_daily_care_plan(diagnosis=diagnosis, patient_name=patient_name)

@router.post("")
async def log_symptom(payload: LogSymptomRequest, account: Dict[str, Any] = Depends(require_roles("patient"))):
    """Log a patient-reported symptom and run real-time AI severity evaluation."""
    require_patient_session(account, payload.patient_id)
    if payload.severity_scale < 1 or payload.severity_scale > 10:
        raise HTTPException(status_code=400, detail="Severity scale must be between 1 and 10")
    
    res = patient_care_agent.evaluate_symptom(
        patient_id=payload.patient_id,
        symptom_name=payload.symptom_name,
        severity=payload.severity_scale,
        notes=payload.notes or ""
    )
    return res
