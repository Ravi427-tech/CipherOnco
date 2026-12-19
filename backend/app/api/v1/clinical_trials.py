from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from backend.app.core.auth import require_roles
from backend.app.agents.clinical_trials_agent import clinical_trials_agent


router = APIRouter(
    prefix="/clinical-trials",
    tags=["ClinicalTrials.gov Registry Search"],
    dependencies=[Depends(require_roles("doctor"))],
)


class TrialSearchRequest(BaseModel):
    condition: str = Field(min_length=2, max_length=120)
    page_size: int = Field(default=10, ge=1, le=20)


class TrialRecord(BaseModel):
    nct_id: str
    title: str
    url: str
    overall_status: str
    last_update: Optional[str] = None
    study_type: str
    phases: List[str]
    conditions: List[str]
    summary: str


class TrialSearchResponse(BaseModel):
    condition: str
    total_count: Optional[int] = None
    studies: List[TrialRecord]
    source: str
    source_url: str
    notice: str


class TrialTrendCount(BaseModel):
    month: Optional[str] = None
    condition: Optional[str] = None
    count: int


class TrialTrendDateRange(BaseModel):
    from_: Optional[str] = Field(default=None, alias="from")
    to: Optional[str] = None


class TrialTrendsResponse(BaseModel):
    topic: str
    total_registry_matches: Optional[int] = None
    sample_size: int
    sample_limit: int
    sample_basis: str
    observed_update_date_range: TrialTrendDateRange
    updates_by_month: List[TrialTrendCount]
    recruitment_status_counts: Dict[str, int]
    recruiting_or_active_count: int
    study_type_counts: Dict[str, int]
    phase_counts: Dict[str, int]
    common_listed_conditions: List[TrialTrendCount]
    recent_studies: List[TrialRecord]
    fetched_at: str
    source: str
    source_url: str
    notice: str

    class Config:
        populate_by_name = True


@router.post("/search", response_model=TrialSearchResponse)
async def search_clinical_trials(
    payload: TrialSearchRequest,
    account: Dict[str, Any] = Depends(require_roles("doctor")),
):
    """Search public registry records using disease terms only, never patient data."""
    condition = " ".join(payload.condition.split())
    try:
        return clinical_trials_agent.search_by_condition(condition, payload.page_size)
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error),
        ) from error


@router.get("/trends", response_model=TrialTrendsResponse)
async def get_clinical_trial_trends(
    account: Dict[str, Any] = Depends(require_roles("doctor")),
):
    """Summarize a bounded, recent-updates sample of public cancer registry records."""
    try:
        return clinical_trials_agent.get_cancer_trends()
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error),
        ) from error
