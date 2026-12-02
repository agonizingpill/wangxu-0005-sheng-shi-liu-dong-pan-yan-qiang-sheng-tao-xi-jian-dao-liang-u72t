"""Tour stops, operating calendars and daily laundry intake counts."""
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from core.access import allow
from core.db import transaction
from domain import calendars
from domain.contracts import ArrivalCount, Correction, Stop, WashDay

router = APIRouter(prefix="/stops", tags=["Tour calendar"])


@router.get("")
def list_stops(
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    offset: Annotated[int, Query(ge=0)] = 0, _=Depends(allow()),
):
    with transaction() as conn:
        return {"items": calendars.list_stops(conn, limit, offset)}


@router.post("", status_code=201)
def add_stop(body: Stop, _=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return calendars.add_stop(conn, body)


@router.get("/{stop_id}/wash-days")
def days(stop_id: int, _=Depends(allow())):
    with transaction() as conn:
        return {"items": calendars.list_days(conn, stop_id)}


@router.post("/{stop_id}/wash-days/{work_on}", status_code=201)
def add_day(stop_id: int, work_on: date, body: WashDay, _=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return calendars.add_day(conn, stop_id, work_on, body)


@router.put("/{stop_id}/wash-days/{work_on}/arrivals")
def put_arrivals(stop_id: int, work_on: date, body: ArrivalCount, _=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return calendars.count_arrivals(conn, stop_id, work_on, body)


@router.post("/{stop_id}/wash-days/{work_on}/corrections", status_code=201)
def correct_arrivals(
    stop_id: int, work_on: date, body: Correction, user=Depends(allow("operator", "admin"))
):
    with transaction() as conn:
        return calendars.correction(conn, stop_id, work_on, body, user["id"])


@router.get("/{stop_id}/corrections")
def list_corrections(stop_id: int, _=Depends(allow())):
    with transaction() as conn:
        return {"items": calendars.corrections(conn, stop_id)}
