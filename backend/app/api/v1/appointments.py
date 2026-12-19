from fastapi import APIRouter, Depends, HTTPException, status
from datetime import date, time
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
import uuid
from backend.app.db.database import get_connection, DATABASE_ERRORS
from backend.app.core.auth import get_current_account, require_patient_access, require_roles

router = APIRouter(
    prefix="/appointments",
    tags=["Clinical Appointments & Scheduling"],
    dependencies=[Depends(get_current_account)],
)

class AppointmentSchema(BaseModel):
    appointment_id: str
    patient_id: str
    doctor_id: str
    appointment_date: str
    appointment_time: str
    appointment_type: str
    status: Optional[str] = "Scheduled"
    notes: Optional[str] = None

class CreateAppointmentSchema(BaseModel):
    patient_id: str
    appointment_date: date
    appointment_time: time
    appointment_type: str = Field(min_length=1, max_length=120)
    notes: Optional[str] = Field(default="", max_length=1000)

@router.get("", response_model=List[AppointmentSchema])
async def list_all_appointments(account: Dict[str, Any] = Depends(require_roles("doctor"))):
    """List all appointments."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM appointments ORDER BY appointment_date ASC, appointment_time ASC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

@router.get("/{patient_id}", response_model=List[AppointmentSchema])
async def get_patient_appointments(patient_id: str, account: Dict[str, Any] = Depends(get_current_account)):
    """List appointments for a given patient."""
    require_patient_access(patient_id, account)
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM appointments WHERE patient_id = ? ORDER BY appointment_date ASC", (patient_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

@router.post("", response_model=AppointmentSchema, status_code=status.HTTP_201_CREATED)
async def schedule_appointment(payload: CreateAppointmentSchema, account: Dict[str, Any] = Depends(require_roles("doctor"))):
    """Schedule a new clinical consultation or radiation session."""
    conn = get_connection()
    try:
        if conn.execute("SELECT 1 FROM patients WHERE patient_id = ?", (payload.patient_id,)).fetchone() is None:
            raise HTTPException(status_code=404, detail="Patient record not found.")
        if conn.execute("SELECT 1 FROM doctors WHERE doctor_id = ?", (account["sub"],)).fetchone() is None:
            raise HTTPException(status_code=403, detail="Doctor profile is not linked to this account.")
        apt_id = f"APT-{uuid.uuid4().hex[:12].upper()}"
        conn.execute("""
        INSERT INTO appointments (
            appointment_id, patient_id, doctor_id, appointment_date, appointment_time, appointment_type, status, notes
        ) VALUES (?, ?, ?, ?, ?, ?, 'Scheduled', ?)
        """, (
            apt_id, payload.patient_id, account["sub"], payload.appointment_date.isoformat(),
            payload.appointment_time.isoformat(timespec="minutes"), payload.appointment_type, payload.notes
        ))
        conn.commit()
        row = conn.execute("SELECT * FROM appointments WHERE appointment_id = ?", (apt_id,)).fetchone()
    except DATABASE_ERRORS as error:
        conn.rollback()
        raise HTTPException(status_code=500, detail="Could not schedule the appointment.") from error
    finally:
        conn.close()
    return dict(row)
