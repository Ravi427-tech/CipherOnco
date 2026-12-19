import uuid
from typing import Dict, Any, List
from backend.app.db.database import get_connection

class PatientCareAgent:
    """
    Patient Care Agent: Generates personalized daily care schedules
    (Morning, Afternoon, Evening tasks), evaluates patient-logged symptoms,
    performs automated triage, and alerts the oncologist when symptoms worsen.
    """
    def __init__(self):
        self.name = "Patient Care & Symptom Monitoring Agent"

    def generate_daily_care_plan(self, diagnosis: str, patient_name: str = "Patient") -> Dict[str, List[Dict[str, str]]]:
        """Return neutral reminders that do not prescribe medication or treatment."""
        return {
            "morning": [
                {"time": "Morning", "task": "Review today's instructions from your care team.", "category": "Care plan"},
                {"time": "Morning", "task": "Take medicines only as prescribed by your clinician.", "category": "Medication"}
            ],
            "afternoon": [
                {"time": "Afternoon", "task": "Record any symptoms or changes you would like to discuss.", "category": "Check-in"},
                {"time": "Afternoon", "task": "Follow your own care team's guidance for meals, activity, and rest.", "category": "Wellness"}
            ],
            "evening": [
                {"time": "Evening", "task": "Check your upcoming visits and prepare questions for your care team.", "category": "Appointments"},
                {"time": "Evening", "task": "Contact your care team if you have concerns; seek urgent help for an emergency.", "category": "Support"}
            ]
        }

    def evaluate_symptom(
        self,
        patient_id: str,
        symptom_name: str,
        severity: int,
        notes: str = ""
    ) -> Dict[str, Any]:
        """
        Evaluates symptom severity on 1-10 scale, determines clinical risk,
        and triggers a doctor alert if severity >= 7.
        """
        alert_doctor = 1 if severity >= 7 else 0

        if severity >= 7:
            risk_level = "High / Critical Priority"
            recommendation = (
                f"{symptom_name} was reported as {severity}/10 and flagged for care-team review. "
                "Follow your clinic's urgent-care instructions. For a severe, sudden, or life-threatening emergency, contact local emergency services."
            )
        elif severity >= 4:
            risk_level = "Moderate Priority"
            recommendation = (
                f"{symptom_name} was reported as {severity}/10. Contact your care team if it persists, worsens, or concerns you."
            )
        else:
            risk_level = "Low Priority"
            recommendation = (
                f"{symptom_name} was reported as {severity}/10. This entry has been recorded; contact your care team if you have concerns."
            )

        # Persist into database
        conn = get_connection()
        cursor = conn.cursor()
        symptom_id = f"SYM-{uuid.uuid4().hex[:12].upper()}"
        cursor.execute("""
        INSERT INTO symptoms (
            symptom_id, patient_id, symptom_name, severity_scale,
            notes, ai_risk, ai_recommendation, alert_doctor
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (symptom_id, patient_id, symptom_name, severity, notes, risk_level, recommendation, alert_doctor))
        conn.commit()
        conn.close()

        return {
            "symptom_id": symptom_id,
            "patient_id": patient_id,
            "symptom_name": symptom_name,
            "severity": severity,
            "risk_level": risk_level,
            "recommendation": recommendation,
            "alert_doctor": bool(alert_doctor)
        }

    def get_patient_symptoms(self, patient_id: str) -> List[Dict[str, Any]]:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM symptoms WHERE patient_id = ? ORDER BY log_date DESC LIMIT 10
        """, (patient_id,))
        rows = cursor.fetchall()
        conn.close()
        return [dict(r) for r in rows]

patient_care_agent = PatientCareAgent()
