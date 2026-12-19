import json
import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from pydantic import BaseModel, ConfigDict
from typing import Any, Dict, List, Literal, Optional
from backend.app.db.database import get_connection
from backend.app.agents.orchestrator import careai_orchestrator
from backend.app.services.prediction_service import PretrainedModelUnavailableError
from backend.app.core.config import settings
from backend.app.core.auth import get_current_account, require_patient_access, require_roles

router = APIRouter(
    prefix="/scans",
    tags=["Scan Analysis & AI Vision"],
    dependencies=[Depends(get_current_account)],
)
MAX_SCAN_UPLOAD_BYTES = 100 * 1024 * 1024

class ScanSummarySchema(BaseModel):
    scan_id: str
    patient_id: str
    scan_type: str
    file_name: str
    file_format: str
    diagnosis: str
    stage: Optional[str] = None
    confidence: Optional[float] = None
    risk_level: Optional[str] = None
    federated_label: Optional[str] = None
    federated_label_confirmed_at: Optional[str] = None
    upload_date: Optional[str] = None
    segmentation_mask_b64: Optional[str] = None
    highlight_b64: Optional[str] = None
    raw_scan_b64: Optional[str] = None
    lesion_cx: Optional[float] = 200.0
    lesion_cy: Optional[float] = 180.0
    lesion_center: Optional[Dict[str, float]] = None


class FederatedScanLabelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: Literal["No Tumor", "Glioma", "Meningioma", "Pituitary"]


@router.get("/{patient_id}", response_model=List[ScanSummarySchema])
async def get_patient_scans(patient_id: str, account: Dict[str, Any] = Depends(get_current_account)):
    """Retrieve scan history for a given patient."""
    require_patient_access(patient_id, account)
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM scans WHERE patient_id = ? ORDER BY upload_date DESC", (patient_id,))
    rows = cursor.fetchall()
    conn.close()
    results = []
    for r in rows:
        d = dict(r)
        cx = d.get('lesion_cx') if d.get('lesion_cx') is not None else 200.0
        cy = d.get('lesion_cy') if d.get('lesion_cy') is not None else 180.0
        d['lesion_center'] = {'cx': cx, 'cy': cy}
        results.append(d)
    return results


@router.put("/{scan_id}/federated-label")
async def confirm_federated_scan_label(
    scan_id: str,
    payload: FederatedScanLabelRequest,
    account: Dict[str, Any] = Depends(require_roles("doctor")),
):
    """Confirm the training label for a brain-MRI research scan stored at this site."""
    conn = get_connection()
    try:
        scan = conn.execute(
            "SELECT scan_type, patient_id, raw_scan_b64 FROM scans WHERE scan_id = ?",
            (scan_id,),
        ).fetchone()
        if scan is None:
            raise HTTPException(status_code=404, detail="Scan record not found.")
        if scan["scan_type"] != "Brain Tumor":
            raise HTTPException(
                status_code=400,
                detail="Only the brain-MRI classification track accepts federated training labels.",
            )
        if not scan["raw_scan_b64"]:
            raise HTTPException(
                status_code=409,
                detail="This scan has no locally stored image preview and cannot enter the site training set.",
            )
        conn.execute(
            """
            UPDATE scans
            SET federated_label = ?, federated_label_confirmed_at = CURRENT_TIMESTAMP
            WHERE scan_id = ?
            """,
            (payload.label, scan_id),
        )
        conn.execute(
            """
            INSERT INTO audit_logs (
                log_id, actor, role, action, resource, patient_id, status, details
            ) VALUES (?, ?, ?, ?, ?, ?, 'SUCCESS', ?)
            """,
            (
                f"AUD-{uuid.uuid4().hex[:12].upper()}",
                account["sub"],
                account["role"],
                "confirm_federated_scan_training_label",
                scan_id,
                scan["patient_id"],
                json.dumps({"confirmed_label": payload.label}, separators=(",", ":")),
            ),
        )
        conn.commit()
        confirmed = conn.execute(
            """
            SELECT federated_label, federated_label_confirmed_at
            FROM scans WHERE scan_id = ?
            """,
            (scan_id,),
        ).fetchone()
        return {
            "scan_id": scan_id,
            "federated_label": confirmed["federated_label"],
            "federated_label_confirmed_at": confirmed["federated_label_confirmed_at"],
            "eligible_for_site_local_training": True,
            "image_shared_with_coordinator": False,
            "notice": (
                "Doctor-confirmed label saved at this site. The image is eligible only for local training; "
                "the site client sends encrypted model updates, never this scan or its label."
            ),
        }
    finally:
        conn.close()


@router.get("/federated-training/summary")
async def get_federated_scan_training_summary(
    account: Dict[str, Any] = Depends(require_roles("doctor")),
):
    """Return counts for this site's locally stored, doctor-labeled brain-MRI scans."""
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_scans,
                SUM(CASE WHEN raw_scan_b64 IS NOT NULL AND federated_label IS NOT NULL THEN 1 ELSE 0 END)
                    AS confirmed_label_count,
                SUM(CASE WHEN raw_scan_b64 IS NOT NULL AND federated_label IS NULL THEN 1 ELSE 0 END)
                    AS needs_label_count
            FROM scans
            WHERE scan_type = 'Brain Tumor'
            """
        ).fetchone()
        counts = dict(row)
        return {
            "total_scans": counts["total_scans"] or 0,
            "confirmed_label_count": counts["confirmed_label_count"] or 0,
            "needs_label_count": counts["needs_label_count"] or 0,
            "minimum_local_examples": settings.FL_MIN_LOCAL_EXAMPLES,
            "eligible_to_train": (counts["confirmed_label_count"] or 0) >= settings.FL_MIN_LOCAL_EXAMPLES,
            "feature_count": 12,
            "parameter_count": 52,
            "notice": (
                "Counts are from this application's local database only. Confirmed scans stay here; "
                "only encrypted model updates are submitted to the federation coordinator."
            ),
        }
    finally:
        conn.close()

@router.post("/upload")
async def upload_and_analyze_scan(
    file: UploadFile = File(...),
    patient_id: str = Form(...),
    target_protocol: str = Form("Brain Tumor"),
    account: Dict[str, Any] = Depends(require_roles("doctor")),
):
    """
    Classify one brain MRI image using the pinned pretrained Hugging Face research model.
    """
    try:
        connection = get_connection()
        try:
            patient_exists = connection.execute(
                "SELECT 1 FROM patients WHERE patient_id = ?",
                (patient_id,),
            ).fetchone()
        finally:
            connection.close()
        if patient_exists is None:
            raise HTTPException(status_code=404, detail="Patient record not found.")

        scan_bytes = await file.read(MAX_SCAN_UPLOAD_BYTES + 1)
        if not scan_bytes:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        if len(scan_bytes) > MAX_SCAN_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Scan upload exceeds the 100 MB limit.")

        result = careai_orchestrator.run_scan_review(
            scan_bytes=scan_bytes,
            patient_id=patient_id,
            target_protocol=target_protocol,
            file_name=file.filename or "uploaded-scan",
        )
        return result
    except HTTPException:
        raise
    except PretrainedModelUnavailableError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Scan Analysis Failed: {str(e)}"
        )
