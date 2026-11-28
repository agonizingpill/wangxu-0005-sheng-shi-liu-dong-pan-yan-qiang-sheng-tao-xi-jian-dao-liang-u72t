"""Station throughput, individual reservations and supervisor confirmations."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import bookings, stations
from domain.contracts import QuotaPlan, Reservation, Station

router = APIRouter(tags=["Laundry station quota"])


@router.get("/stops/{stop_id}/stations")
def list_stations(stop_id: int, _=Depends(allow())):
    with transaction() as conn:
        return {"items": stations.stations(conn, stop_id)}


@router.post("/stops/{stop_id}/stations", status_code=201)
def add_station(stop_id: int, body: Station, _=Depends(allow("admin"))):
    with transaction() as conn:
        return stations.add_station(conn, stop_id, body)


@router.post("/quota-plans", status_code=201)
def open_plan(body: QuotaPlan, user=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return bookings.open_plan(conn, body.estimate_id, user["id"])


@router.get("/quota-plans/{plan_id}")
def get_plan(plan_id: int, _=Depends(allow())):
    with transaction() as conn:
        return bookings.preview(conn, plan_id)


@router.put("/quota-plans/{plan_id}/stations/{station_id}")
def reserve_slot(plan_id: int, station_id: int, body: Reservation, _=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return bookings.put_quota(conn, plan_id, station_id, body.sleeves)


@router.post("/quota-plans/{plan_id}/confirm")
def confirm(plan_id: int, user=Depends(allow("admin"))):
    with transaction() as conn:
        return bookings.confirm(conn, plan_id, user["id"])
