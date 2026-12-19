from fastapi import APIRouter, Depends
from typing import Dict, Any, List
from backend.app.db.database import get_connection, is_postgres
from backend.app.core.auth import require_roles

router = APIRouter(
    prefix="/system",
    tags=["Hospital Administration & Audit Logs"],
    dependencies=[Depends(require_roles("doctor"))],
)

@router.get("/summary")
async def get_system_summary():
    """Return dashboard counts computed from current local records."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM patients")
        total_patients = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM patients WHERE LOWER(status) = 'active'")
        active_patients = cursor.fetchone()[0]
        cursor.execute(
            """
            SELECT COUNT(*) FROM symptoms
            WHERE reviewed_at IS NULL AND (alert_doctor = 1 OR severity_scale >= 7)
            """
        )
        symptom_alerts = cursor.fetchone()[0]
        cursor.execute(
            """
            SELECT COUNT(*) FROM symptoms
            WHERE reviewed_at IS NULL AND severity_scale >= 7
            """
        )
        high_severity_reports = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM treatments WHERE status = 'Pending Review'")
        pending_plans = cursor.fetchone()[0]
        if is_postgres():
            cursor.execute(
                """
                SELECT COUNT(*) FROM appointments
                WHERE status = 'Scheduled'
                  AND appointment_date::date BETWEEN CURRENT_DATE AND CURRENT_DATE + 7
                """
            )
        else:
            cursor.execute(
                """
                SELECT COUNT(*) FROM appointments
                WHERE status = 'Scheduled'
                  AND date(appointment_date) BETWEEN date('now') AND date('now', '+7 days')
                """
            )
        upcoming_visits = cursor.fetchone()[0]
        return {
            "total_patients": total_patients,
            "active_patients": active_patients,
            "symptom_alerts": symptom_alerts,
            "high_risk_alerts": high_severity_reports,
            "pending_plans": pending_plans,
            "upcoming_visits": upcoming_visits,
        }
    finally:
        conn.close()

@router.get("/integrations")
async def list_integrations():
    """List connected hospital external integrations (PACS, HL7 FHIR, SMS, SMTP)."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM external_integrations")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

@router.get("/audit-logs")
async def list_audit_logs():
    """List system security & clinical audit logs."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM audit_logs ORDER BY timestamp DESC LIMIT 20")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]
