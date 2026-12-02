"""Build a continuous calendar record and extract only observed operating days."""
from datetime import timedelta

from core.errors import DomainError

MIN_OPEN_DAYS = 12


def sample_epoch(conn, stop_id, target_on):
    """Ledger version of the training sample for ``target_on``.

    Only days strictly before the target day train the forecast, so a correction
    that later states the target day's own actual count cannot make its forecast
    stale; that forecast stays usable for reconciliation.
    """
    row = conn.execute(
        "SELECT coalesce(max(revision), 0) AS epoch FROM wash_days "
        "WHERE stop_id=%s AND work_on<%s",
        (stop_id, target_on),
    ).fetchone()
    return row["epoch"]


def snapshot(conn, stop, target_on):
    if not stop["starts_on"] <= target_on <= stop["ends_on"]:
        raise DomainError(409, "Forecast target falls outside the tour stop")
    rows = conn.execute(
        "SELECT * FROM wash_days WHERE stop_id=%s AND work_on<=%s ORDER BY work_on",
        (stop["id"], target_on),
    ).fetchall()
    indexed = {row["work_on"]: row for row in rows}
    target = indexed.get(target_on)
    if target is None or not target["is_open"]:
        raise DomainError(409, "Forecast target must be a registered open laundry day")
    if target["received_sleeves"] is not None:
        raise DomainError(409, "Forecast target already has an observed intake count")
    data = []
    for offset in range((target_on - stop["starts_on"]).days):
        date = stop["starts_on"] + timedelta(days=offset)
        observed = indexed.get(date)
        if observed is None:
            raise DomainError(409, f"Wash calendar is missing {date.isoformat()}")
        count = observed["received_sleeves"]
        if observed["is_open"] and count is None:
            raise DomainError(409, f"Open day {date.isoformat()} still needs its arrival count")
        data.append({"date": date.isoformat(), "open": observed["is_open"], "sleeves": count})
    if sum(row["open"] for row in data) < MIN_OPEN_DAYS:
        raise DomainError(409, f"At least {MIN_OPEN_DAYS} observed open days are needed")
    return data
