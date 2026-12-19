import datetime
from typing import Dict, Any, Tuple
from backend.app.db.database import get_connection

class IntakeAgent:
    """
    Intake Agent: Responsible for Patient Onboarding, Data Validation,
    Medical & Family History Collection, and EHR Profile Assembly.
    """
    def __init__(self):
        self.name = "Intake & Triage Agent"

    def register_patient(self, patient_data: Dict[str, Any]) -> Tuple[bool, str, Dict[str, Any]]:
        # 1. Validation
        required_fields = ["full_name", "age", "gender"]
        for field in required_fields:
            if not patient_data.get(field):
                return False, f"Validation Error: '{field}' is a mandatory clinical intake requirement.", {}

        # 2. Normalize and construct EHR identifier
        conn = get_connection()
        cursor = conn.cursor()

        patient_id = patient_data.get("patient_id")
        if not patient_id:
            cursor.execute("SELECT COUNT(*) FROM patients")
            count = cursor.fetchone()[0] + 1
            patient_id = f"PT-{1000 + count}"

        full_name = str(patient_data.get("full_name")).strip()
        age = str(patient_data.get("age")).strip()
        gender = str(patient_data.get("gender", "Female")).strip()
        contact = str(patient_data.get("contact", "+1 (555) 000-0000")).strip()
        emergency_contact = str(patient_data.get("emergency_contact", "Family Contact: +1 (555) 000-0001")).strip()
        blood_group = str(patient_data.get("blood_group", "O+")).strip()
        allergies = str(patient_data.get("allergies", "No known drug allergies (NKDA)")).strip()
        medical_history = str(patient_data.get("medical_history", "No prior chronic illness reported.")).strip()
        family_history = str(patient_data.get("family_history", "No reported familial oncology history.")).strip()
        diagnosis_history = str(patient_data.get("diagnosis_history", "Initial diagnostic evaluation pending.")).strip()
        previous_treatments = str(patient_data.get("previous_treatments", "None.")).strip()
        medications = str(patient_data.get("medications", "None currently prescribed.")).strip()
        doctor_notes = str(patient_data.get("doctor_notes", "Patient successfully onboarded via CareAI Intake Agent.")).strip()
        status = patient_data.get("status", "Active")

        # 3. Upsert into database
        cursor.execute("""
        INSERT INTO patients (
            patient_id, full_name, age, gender, contact, emergency_contact, blood_group,
            allergies, medical_history, family_history, diagnosis_history, previous_treatments,
            medications, doctor_notes, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT (patient_id) DO UPDATE SET
            full_name = excluded.full_name,
            age = excluded.age,
            gender = excluded.gender,
            contact = excluded.contact,
            emergency_contact = excluded.emergency_contact,
            blood_group = excluded.blood_group,
            allergies = excluded.allergies,
            medical_history = excluded.medical_history,
            family_history = excluded.family_history,
            diagnosis_history = excluded.diagnosis_history,
            previous_treatments = excluded.previous_treatments,
            medications = excluded.medications,
            doctor_notes = excluded.doctor_notes,
            status = excluded.status
        """, (
            patient_id, full_name, age, gender, contact, emergency_contact, blood_group,
            allergies, medical_history, family_history, diagnosis_history, previous_treatments,
            medications, doctor_notes, status
        ))
        conn.commit()
        conn.close()

        record = {
            "patient_id": patient_id,
            "full_name": full_name,
            "age": age,
            "gender": gender,
            "status": status,
            "intake_timestamp": datetime.datetime.now().isoformat()
        }

        return True, f"Patient {full_name} ({patient_id}) verified and successfully registered in EHR.", record

    def get_patient(self, patient_id: str) -> Dict[str, Any]:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,))
        row = cursor.fetchone()
        conn.close()
        return dict(row) if row else {}

    def search_patients(self, query: str = "") -> list:
        conn = get_connection()
        cursor = conn.cursor()
        if query:
            cursor.execute("""
                SELECT * FROM patients 
                WHERE full_name LIKE ? OR patient_id LIKE ? OR diagnosis_history LIKE ?
                ORDER BY created_at DESC
            """, (f"%{query}%", f"%{query}%", f"%{query}%"))
        else:
            cursor.execute("SELECT * FROM patients ORDER BY created_at DESC")
        rows = cursor.fetchall()
        conn.close()
        return [dict(r) for r in rows]

intake_agent = IntakeAgent()
