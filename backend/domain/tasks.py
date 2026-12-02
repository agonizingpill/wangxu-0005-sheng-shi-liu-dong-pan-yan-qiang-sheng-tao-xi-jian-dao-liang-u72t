"""Dispatch the open-day workload fit requested by the calendar API."""
from core.errors import DomainError
from domain.forecasts import KIND, finish_forecast


def run(conn, kind, payload):
    if kind == KIND:
        return finish_forecast(conn, payload["stop_id"], payload["target_on"], payload["sample_revision"])
    raise DomainError(422, "Unsupported laundry workload job")
