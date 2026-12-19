from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from typing import Optional, List, Dict, Any

from backend.app.db.database import get_connection
from backend.app.core.auth import get_current_account, require_patient_access, require_roles

router = APIRouter(prefix="/patients", tags=["Patient EHR Management"])

class PatientSchema(BaseModel):
    patient_id: str
    full_name: str
    age: str
    gender: str
    contact: Optional[str] = None
    emergency_contact: Optional[str] = None
    blood_group: Optional[str] = None
    allergies: Optional[str] = None
    medical_history: Optional[str] = None
    family_history: Optional[str] = None
    diagnosis_history: Optional[str] = None
    previous_treatments: Optional[str] = None
    medications: Optional[str] = None
    doctor_notes: Optional[str] = None
    status: Optional[str] = "Active"

class PatientCreateSchema(BaseModel):
    full_name: str
    age: str
    gender: str
    contact: Optional[str] = ""
    emergency_contact: Optional[str] = ""
    blood_group: Optional[str] = "O+"
    allergies: Optional[str] = "None"
    medical_history: Optional[str] = "None"
    family_history: Optional[str] = "None"
    diagnosis_history: Optional[str] = "Pending Diagnostics"
    previous_treatments: Optional[str] = "None"
    medications: Optional[str] = "None"
    doctor_notes: Optional[str] = ""

@router.get("", response_model=List[PatientSchema])
async def list_patients(account: Dict[str, Any] = Depends(require_roles("doctor"))):
    """Retrieve all patient records from the SQLite EHR database."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM patients ORDER BY created_at ASC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

@router.get("/{patient_id}", response_model=PatientSchema)
async def get_patient(patient_id: str, account: Dict[str, Any] = Depends(get_current_account)):
    """Retrieve a single patient record by ID."""
    require_patient_access(patient_id, account)
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Patient record not found")
    return dict(row)

@router.post("", response_model=PatientSchema, status_code=status.HTTP_201_CREATED)
async def create_patient(payload: PatientCreateSchema, account: Dict[str, Any] = Depends(require_roles("doctor"))):
    """Register a new patient record in the EHR database."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Generate next Patient ID (PT-XXXX)
    cursor.execute("SELECT COUNT(*) FROM patients")
    count = cursor.fetchone()[0] + 1001
    new_pid = f"PT-{count}"
    
    cursor.execute("""
    INSERT INTO patients (
        patient_id, full_name, age, gender, contact, emergency_contact,
        blood_group, allergies, medical_history, family_history,
        diagnosis_history, previous_treatments, medications, doctor_notes, status
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Active')
    """, (
        new_pid, payload.full_name, payload.age, payload.gender, payload.contact,
        payload.emergency_contact, payload.blood_group, payload.allergies,
        payload.medical_history, payload.family_history, payload.diagnosis_history,
        payload.previous_treatments, payload.medications, payload.doctor_notes
    ))
    conn.commit()
    
    cursor.execute("SELECT * FROM patients WHERE patient_id = ?", (new_pid,))
    new_row = cursor.fetchone()
    conn.close()
    return dict(new_row)

@router.put("/{patient_id}", response_model=PatientSchema)
async def update_patient(patient_id: str, payload: PatientSchema, account: Dict[str, Any] = Depends(require_roles("doctor"))):
    """Update patient record."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    UPDATE patients SET
        full_name = ?, age = ?, gender = ?, contact = ?, emergency_contact = ?,
        blood_group = ?, allergies = ?, medical_history = ?, family_history = ?,
        diagnosis_history = ?, previous_treatments = ?, medications = ?, doctor_notes = ?, status = ?
    WHERE patient_id = ?
    """, (
        payload.full_name, payload.age, payload.gender, payload.contact, payload.emergency_contact,
        payload.blood_group, payload.allergies, payload.medical_history, payload.family_history,
        payload.diagnosis_history, payload.previous_treatments, payload.medications, payload.doctor_notes, payload.status,
        patient_id
    ))
    conn.commit()
    
    cursor.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,))
    updated_row = cursor.fetchone()
    conn.close()
    if not updated_row:
        raise HTTPException(status_code=404, detail="Patient record not found")
    return dict(updated_row)
