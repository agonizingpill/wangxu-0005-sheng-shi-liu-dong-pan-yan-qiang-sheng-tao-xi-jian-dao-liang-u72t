"""Endpoint for planned laundry workload and its out-of-sample history."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import forecasts
from domain.contracts import EstimateRequest

router = APIRouter(tags=["Wash workload forecast"])


@router.post("/stops/{stop_id}/estimates", status_code=202)
def request_forecast(stop_id: int, body: EstimateRequest, _=Depends(allow("admin", "operator"))):
    with transaction() as conn:
        return forecasts.request_forecast(conn, stop_id, body.target_on)


@router.get("/stops/{stop_id}/estimates")
def list_estimates(stop_id: int, _=Depends(allow())):
    with transaction() as conn:
        return {"items": forecasts.estimates(conn, stop_id)}


@router.get("/estimates/{estimate_id}")
def get_estimate(estimate_id: int, _=Depends(allow())):
    with transaction() as conn:
        return forecasts.estimate(conn, estimate_id)
