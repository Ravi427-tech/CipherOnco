from fastapi import APIRouter, Depends, HTTPException

from backend.app.agents.federated_analytics_agent import federated_analytics_agent
from backend.app.core.auth import require_roles

router = APIRouter(
    prefix="/federated-analytics",
    tags=["Federated Analytics"],
    dependencies=[Depends(require_roles("doctor"))],
)


@router.post("/simulate")
def simulate_encrypted_federated_analytics():
    """Run a synthetic-only homomorphic analytics round; does not access patient records."""
    try:
        return federated_analytics_agent.run_synthetic_aggregation()
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
