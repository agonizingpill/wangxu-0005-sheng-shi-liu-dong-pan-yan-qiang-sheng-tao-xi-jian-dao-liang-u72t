"""Public API for tour laundry preparation."""
from fastapi import APIRouter

from domain import booking_routes, calendar_routes, forecast_routes

router = APIRouter()
for service in (calendar_routes, forecast_routes, booking_routes):
    router.include_router(service.router)
