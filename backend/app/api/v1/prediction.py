from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, status
from backend.app.schemas.health_schemas import PredictionResultSchema
from backend.app.services.prediction_service import PretrainedModelUnavailableError, prediction_service
from backend.app.core.auth import require_roles

router = APIRouter(
    prefix="/prediction",
    tags=["AI Prediction & DICOM Engine"],
    dependencies=[Depends(require_roles("doctor"))],
)

@router.post("/analyze-dicom", response_model=PredictionResultSchema)
async def analyze_dicom_image(
    file: UploadFile = File(...),
    target_disease: str = Form("Brain Tumor")
):
    """
    Classify one brain MRI image with a pinned pretrained Hugging Face research model.
    """
    try:
        contents = await file.read()
        result = prediction_service.run_pipeline(contents, target_disease=target_disease)
        return result
    except PretrainedModelUnavailableError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"DICOM Analysis Pipeline Failed: {str(e)}"
        )
