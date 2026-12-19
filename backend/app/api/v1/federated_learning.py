from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field

from backend.app.agents.federated_learning_agent import (
    FEDERATED_TASKS,
    federated_learning_agent,
)
from backend.app.core.auth import require_roles


router = APIRouter(
    prefix="/federated-learning",
    tags=["Federated Learning"],
)


class SiteCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    site_name: str = Field(min_length=1, max_length=120)


class SiteStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["active", "revoked"]


class RoundCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task_id: str = Field(min_length=1, max_length=80)
    parameter_count: int = Field(default=8, ge=1, le=256)
    minimum_sites: int = Field(default=2, ge=2)


class SyntheticRoundCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task_id: str = Field(min_length=1, max_length=80)
    parameter_count: int = Field(default=8, ge=1, le=256)


class EncryptedValue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ciphertext: str = Field(min_length=1, max_length=1300, pattern=r"^[0-9]+$")
    exponent: int = Field(ge=-100, le=0)


class EncryptedUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    encrypted_parameters: list[EncryptedValue] = Field(min_length=1, max_length=256)
    encrypted_example_count: EncryptedValue


def require_federated_site(
    x_fl_site_id: str = Header(default="", alias="X-FL-Site-ID"),
    x_fl_site_token: str = Header(default="", alias="X-FL-Site-Token"),
) -> str:
    if not federated_learning_agent.authenticate_site(x_fl_site_id, x_fl_site_token):
        raise HTTPException(status_code=401, detail="Federated site credentials are invalid or revoked.")
    return x_fl_site_id


@router.get("/tasks", dependencies=[Depends(require_roles("doctor"))])
def list_federated_tasks() -> dict[str, Any]:
    return {
        "tasks": [
            {"task_id": task_id, **metadata}
            for task_id, metadata in FEDERATED_TASKS.items()
        ],
        "notice": (
            "Task entries are research-track definitions only. Each task requires an independently "
            "validated site-local training adapter and compatible datasets."
        ),
    }


@router.get("/sites", dependencies=[Depends(require_roles("doctor"))])
def list_sites() -> list[dict[str, Any]]:
    return federated_learning_agent.list_sites()


@router.post("/sites", status_code=201, dependencies=[Depends(require_roles("doctor"))])
def create_site(payload: SiteCreate, response: Response) -> dict[str, str]:
    response.headers["Cache-Control"] = "no-store"
    try:
        return federated_learning_agent.create_site(payload.site_name)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.patch("/sites/{site_id}", dependencies=[Depends(require_roles("doctor"))])
def update_site_status(site_id: str, payload: SiteStatusUpdate) -> dict[str, Any]:
    try:
        return federated_learning_agent.set_site_status(site_id, payload.status)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/sites/{site_id}/rotate-token", dependencies=[Depends(require_roles("doctor"))])
def rotate_site_token(site_id: str, response: Response) -> dict[str, str]:
    response.headers["Cache-Control"] = "no-store"
    try:
        return federated_learning_agent.rotate_site_token(site_id)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("/rounds", dependencies=[Depends(require_roles("doctor"))])
def list_rounds() -> list[dict[str, Any]]:
    return federated_learning_agent.list_rounds()


@router.post("/rounds", status_code=201, dependencies=[Depends(require_roles("doctor"))])
def create_round(payload: RoundCreate) -> dict[str, Any]:
    try:
        return federated_learning_agent.create_round(
            payload.task_id,
            payload.parameter_count,
            payload.minimum_sites,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/demo-round", status_code=201, dependencies=[Depends(require_roles("doctor"))])
def run_synthetic_example(payload: SyntheticRoundCreate) -> dict[str, Any]:
    try:
        return federated_learning_agent.run_synthetic_example(
            payload.task_id,
            payload.parameter_count,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.get("/models", dependencies=[Depends(require_roles("doctor"))])
def list_models() -> list[dict[str, Any]]:
    return federated_learning_agent.list_models()


@router.get("/rounds/{round_id}/config")
def get_site_round_config(
    round_id: str,
    site_id: str = Depends(require_federated_site),
) -> dict[str, Any]:
    try:
        return federated_learning_agent.get_round_config(round_id, site_id)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/rounds/{round_id}/updates")
def submit_site_update(
    round_id: str,
    payload: EncryptedUpdate,
    site_id: str = Depends(require_federated_site),
) -> dict[str, Any]:
    try:
        return federated_learning_agent.submit_encrypted_update(
            round_id,
            site_id,
            [item.model_dump() for item in payload.encrypted_parameters],
            payload.encrypted_example_count.model_dump(),
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
