"""Reserve stop-specific station slots and seal complete allocations."""
from core.errors import DomainError
from domain.calendars import day, stop
from domain.demand_series import sample_epoch
from domain.forecasts import estimate
from domain.stations import station


def plan(conn, plan_id, *, lock=False):
    clause = " FOR UPDATE OF p" if lock else ""
    result = conn.execute(
        """
        SELECT p.*, e.sample_revision, (e.result->>'recommended_sleeves')::int AS recommended_sleeves
        FROM quota_plans p JOIN wash_estimates e ON p.estimate_id=e.id WHERE p.id=%s
        """ + clause,
        (plan_id,),
    ).fetchone()
    if result is None:
        raise DomainError(404, "Laundry quota plan not found")
    return result


def preview(conn, plan_id):
    selected = plan(conn, plan_id)
    allocations = conn.execute(
        """
        SELECT q.station_id,s.station_code,q.sleeves,
               (s.shift_minutes / s.minutes_per_batch) * s.sleeve_batch_size AS sleeve_capacity,
               ((q.sleeves+s.sleeve_batch_size-1)/s.sleeve_batch_size)*s.minutes_per_batch AS reserved_minutes
        FROM station_quotas q JOIN wash_stations s ON q.station_id=s.id
        WHERE q.plan_id=%s ORDER BY s.station_code
        """,
        (plan_id,),
    ).fetchall()
    unassigned = selected["recommended_sleeves"] - sum(row["sleeves"] for row in allocations)
    return {"plan": selected, "allocations": allocations, "unassigned_sleeves": unassigned}


def pending_day(conn, stop_id, target_on):
    if day(conn, stop_id, target_on)["received_sleeves"] is not None:
        raise DomainError(409, "This laundry day already has its actual count")


def open_plan(conn, estimate_id, user_id):
    forecast = estimate(conn, estimate_id)
    if not forecast["available"]:
        raise DomainError(
            409, "Only a forecast built from the latest ledger and still awaiting its intake can be planned"
        )
    stop(conn, forecast["stop_id"], lock=True)
    pending_day(conn, forecast["stop_id"], forecast["target_on"])
    created = conn.execute(
        """
        INSERT INTO quota_plans (estimate_id,stop_id,target_on,created_by)
        VALUES (%s,%s,%s,%s) RETURNING id
        """,
        (estimate_id, forecast["stop_id"], forecast["target_on"], user_id),
    ).fetchone()
    return preview(conn, created["id"])


def put_quota(conn, plan_id, station_id, sleeves):
    selected = plan(conn, plan_id, lock=True)
    if selected["status"] != "draft":
        raise DomainError(409, "A confirmed quota plan is immutable")
    stop_id = selected["stop_id"]
    selected_station = station(conn, stop_id, station_id)
    if sleeves > selected_station["sleeve_capacity"]:
        raise DomainError(409, "Requested sleeves exceed this station's whole-basket capacity")

    others = conn.execute(
        "SELECT coalesce(sum(sleeves),0) AS count FROM station_quotas WHERE plan_id=%s AND station_id<>%s",
        (plan_id, station_id),
    ).fetchone()["count"]
    if others + sleeves > selected["recommended_sleeves"]:
        raise DomainError(409, "Station allocations exceed this day's forecast plus reserve")
    if sleeves:
        conn.execute(
            """
            INSERT INTO station_quotas(plan_id,station_id,stop_id,sleeves) VALUES (%s,%s,%s,%s)
            ON CONFLICT (plan_id,station_id) DO UPDATE SET sleeves=excluded.sleeves
            """,
            (plan_id, station_id, stop_id, sleeves),
        )
    else:
        conn.execute("DELETE FROM station_quotas WHERE plan_id=%s AND station_id=%s", (plan_id, station_id))
    return preview(conn, plan_id)


def confirm(conn, plan_id, user_id):
    selected = plan(conn, plan_id, lock=True)
    if selected["status"] != "draft":
        raise DomainError(409, "Laundry quota plan is already confirmed")
    stop(conn, selected["stop_id"], lock=True)
    pending_day(conn, selected["stop_id"], selected["target_on"])
    if selected["sample_revision"] != sample_epoch(conn, selected["stop_id"], selected["target_on"]):
        raise DomainError(
            409, "A correction changed this day's sample; open a plan from its latest forecast"
        )
    if preview(conn, plan_id)["unassigned_sleeves"]:
        raise DomainError(409, "Assign the remaining sleeves before confirming the plan")
    conn.execute(
        "UPDATE quota_plans SET status='confirmed',confirmed_by=%s,confirmed_at=now() WHERE id=%s",
        (user_id, plan_id),
    )
    return preview(conn, plan_id)
