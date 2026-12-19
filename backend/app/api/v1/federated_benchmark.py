import json
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from backend.app.core.auth import require_roles
from backend.app.db.database import get_connection
from federated.benchmark import run_brain_mri_benchmark


router = APIRouter(
    prefix="/federated-learning/benchmark",
    tags=["Federated Learning Benchmark"],
    dependencies=[Depends(require_roles("doctor"))],
)


class BenchmarkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    repeats: int = Field(default=3, ge=1, le=10)
    rounds: int = Field(default=12, ge=2, le=30)
    local_epochs: int = Field(default=3, ge=1, le=10)


@router.post("", status_code=201)
def run_benchmark(payload: BenchmarkRequest) -> dict[str, Any]:
    try:
        result = run_brain_mri_benchmark(
            repeats=payload.repeats,
            rounds=payload.rounds,
            local_epochs=payload.local_epochs,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    experiment_id = f"FLX-{uuid.uuid4().hex[:12].upper()}"
    persisted_result = {"experiment_id": experiment_id, **result}
    connection = get_connection()
    try:
        connection.execute(
            """
            INSERT INTO federated_experiments (experiment_id, task_id, result_json)
            VALUES (?, ?, ?)
            """,
            (
                experiment_id,
                result["task_id"],
                json.dumps(persisted_result, separators=(",", ":")),
            ),
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return persisted_result


@router.get("")
def list_benchmarks() -> list[dict[str, Any]]:
    connection = get_connection()
    try:
        rows = connection.execute(
            """
            SELECT experiment_id, result_json, created_at
            FROM federated_experiments
            ORDER BY created_at DESC LIMIT 25
            """
        ).fetchall()
        results = []
        for row in rows:
            result = json.loads(row["result_json"])
            result["created_at"] = str(row["created_at"])
            results.append(result)
        return results
    finally:
        connection.close()
