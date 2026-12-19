from fastapi import APIRouter, Depends, Response, HTTPException, status
from typing import Dict, Any
from backend.app.schemas.health_schemas import PredictionResultSchema
from backend.app.services.report_service import report_service
from backend.app.core.auth import get_current_account, require_patient_access

router = APIRouter(prefix="/reports", tags=["HL7 FHIR & Clinical Reports"])

@router.post("/fhir-json")
async def generate_fhir_report(
    prediction_result: PredictionResultSchema,
    account: Dict[str, Any] = Depends(get_current_account),
) -> Dict[str, Any]:
    """
    Generates standardized HL7 FHIR R4 DiagnosticReport JSON payload containing SNOMED CT and LOINC codes.
    """
    require_patient_access(prediction_result.dicom_metadata.patient_id, account)
    try:
        fhir_payload = report_service.generate_fhir_diagnostic_report(prediction_result)
        return fhir_payload
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"FHIR Generation Error: {str(e)}"
        )

@router.post("/download-pdf")
async def download_clinical_pdf(
    prediction_result: PredictionResultSchema,
    account: Dict[str, Any] = Depends(get_current_account),
):
    """
    Generates and returns printable PDF diagnostic report.
    """
    require_patient_access(prediction_result.dicom_metadata.patient_id, account)
    try:
        pdf_bytes = report_service.generate_pdf_report(prediction_result)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=DiagnosticReport_{prediction_result.dicom_metadata.patient_id}.pdf"}
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"PDF Generation Error: {str(e)}"
        )
