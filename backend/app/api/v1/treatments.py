from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, Literal
from backend.app.db.database import get_connection
from backend.app.agents.treatment_agent import treatment_agent
from backend.app.core.auth import get_current_account, require_patient_access, require_roles

router = APIRouter(
    prefix="/treatments",
    tags=["Treatment Planning"],
    dependencies=[Depends(get_current_account)],
)

class GeneratePlanRequest(BaseModel):
    patient_id: str

class UpdateStatusRequest(BaseModel):
    status: Literal["Approved", "Modified", "Rejected"]
    doctor_notes: Optional[str] = ""

class SavePlanDraftRequest(BaseModel):
    plan_type: str = Field(default="Clinician-authored plan draft", min_length=1, max_length=200)
    technique: str = Field(default="", max_length=200)
    total_dose_gy: Optional[float] = Field(default=None, gt=0, le=500)
    fractions: Optional[int] = Field(default=None, ge=1, le=1000)
    schedule: Optional[str] = Field(default=None, max_length=500)
    intent: Optional[str] = Field(default=None, max_length=500)
    doctor_notes: str = Field(default="", max_length=4000)
    patient_instructions: str = Field(default="", max_length=2000)

@router.get("/{patient_id}")
async def get_patient_treatment(patient_id: str, account: Dict[str, Any] = Depends(get_current_account)):
    """Fetch the latest treatment plan for a patient."""
    require_patient_access(patient_id, account)
    plan = treatment_agent.get_patient_treatment(
        patient_id,
        approved_only=account["role"] == "patient",
    )
    if not plan:
        raise HTTPException(status_code=404, detail="No treatment plan found for patient")
    if account["role"] == "patient":
        if not plan:
            raise HTTPException(status_code=404, detail="No doctor-approved advice slip is available.")
        plan.pop("doctor_notes", None)
    return plan

@router.post("/generate")
async def generate_treatment_plan(payload: GeneratePlanRequest, account: Dict[str, Any] = Depends(require_roles("doctor"))):
    """Create an empty clinician-authored plan draft; no treatment is recommended."""
    try:
        conn = get_connection()
        try:
            patient_exists = conn.execute(
                "SELECT 1 FROM patients WHERE patient_id = ?",
                (payload.patient_id,),
            ).fetchone()
        finally:
            conn.close()
        if patient_exists is None:
            raise HTTPException(status_code=404, detail="Patient record not found.")
        plan = treatment_agent.generate_plan(patient_id=payload.patient_id)
        return plan
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate treatment plan: {str(e)}")

@router.put("/{treatment_id}/draft")
async def save_treatment_draft(
    treatment_id: str,
    payload: SavePlanDraftRequest,
    account: Dict[str, Any] = Depends(require_roles("doctor")),
):
    """Save clinician-entered plan details to a draft."""
    plan = treatment_agent.save_plan_draft(treatment_id, payload.model_dump())
    if not plan:
        raise HTTPException(status_code=404, detail="Treatment draft not found")
    return plan

@router.put("/{treatment_id}/status")
async def update_treatment_status(treatment_id: str, payload: UpdateStatusRequest, account: Dict[str, Any] = Depends(require_roles("doctor"))):
    """Doctor Approve, Modify, or Reject treatment plan action."""
    try:
        success = treatment_agent.update_plan_status(
            treatment_id=treatment_id,
            new_status=payload.status,
            doctor_notes=payload.doctor_notes
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    if not success:
        raise HTTPException(status_code=404, detail="Treatment plan not found")
    return {"status": "success", "treatment_id": treatment_id, "new_status": payload.status}
