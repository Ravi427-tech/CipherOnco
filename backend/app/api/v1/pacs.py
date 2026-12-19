import re

from fastapi import APIRouter, Depends, HTTPException, Response

from backend.app.core.auth import require_roles
from backend.app.db.database import get_connection
from backend.app.services.pacs_service import (
    DicomWebClient,
    PacsNotConfiguredError,
    PacsResourceLimitError,
    PacsUpstreamError,
)


def prevent_caching(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(
    prefix="/pacs",
    tags=["DICOMweb PACS"],
    dependencies=[Depends(require_roles("doctor")), Depends(prevent_caching)],
)
UID_PATTERN = re.compile(r"^[0-9]+(?:\.[0-9]+)*$")


def validate_patient(patient_id: str) -> str:
    connection = get_connection()
    try:
        patient = connection.execute(
            "SELECT full_name FROM patients WHERE patient_id = ?",
            (patient_id,),
        ).fetchone()
    finally:
        connection.close()
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient record not found.")
    return patient["full_name"]


def validate_uid(uid: str) -> None:
    if len(uid) > 64 or not UID_PATTERN.fullmatch(uid):
        raise HTTPException(status_code=400, detail="Invalid DICOM UID.")


def client_or_http_error() -> DicomWebClient:
    try:
        return DicomWebClient()
    except PacsNotConfiguredError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error),
        ) from error


def translate_upstream_error(error: PacsUpstreamError) -> HTTPException:
    return HTTPException(status_code=502, detail=str(error))


@router.get("/patients/{patient_id}/studies")
def find_patient_studies(
    patient_id: str,
):
    patient_name = validate_patient(patient_id)
    try:
        return client_or_http_error().list_studies(patient_id, patient_name)
    except PacsResourceLimitError as error:
        raise HTTPException(status_code=413, detail=str(error)) from error
    except PacsUpstreamError as error:
        raise translate_upstream_error(error) from error


@router.get("/patients/{patient_id}/studies/{study_uid}/series")
def list_study_series(
    patient_id: str,
    study_uid: str,
):
    validate_patient(patient_id)
    validate_uid(study_uid)
    try:
        return client_or_http_error().list_series(patient_id, study_uid)
    except PacsResourceLimitError as error:
        raise HTTPException(status_code=413, detail=str(error)) from error
    except PacsUpstreamError as error:
        raise translate_upstream_error(error) from error


@router.get("/patients/{patient_id}/studies/{study_uid}/series/{series_uid}/instances")
def list_series_instances(
    patient_id: str,
    study_uid: str,
    series_uid: str,
):
    validate_patient(patient_id)
    validate_uid(study_uid)
    validate_uid(series_uid)
    try:
        return client_or_http_error().list_instances(patient_id, study_uid, series_uid)
    except PacsResourceLimitError as error:
        raise HTTPException(status_code=413, detail=str(error)) from error
    except PacsUpstreamError as error:
        raise translate_upstream_error(error) from error


@router.get(
    "/patients/{patient_id}/studies/{study_uid}/series/{series_uid}/instances/{instance_uid}"
)
def retrieve_series_instance(
    patient_id: str,
    study_uid: str,
    series_uid: str,
    instance_uid: str,
):
    validate_patient(patient_id)
    validate_uid(study_uid)
    validate_uid(series_uid)
    validate_uid(instance_uid)
    try:
        content = client_or_http_error().retrieve_instance(
            patient_id,
            study_uid,
            series_uid,
            instance_uid,
        )
    except PacsResourceLimitError as error:
        raise HTTPException(status_code=413, detail=str(error)) from error
    except PacsUpstreamError as error:
        raise translate_upstream_error(error) from error
    if content is None:
        raise HTTPException(status_code=404, detail="DICOM instance not found for this patient.")
    return Response(
        content=content,
        media_type="application/dicom",
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )
