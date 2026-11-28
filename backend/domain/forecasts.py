"""Queue one calculation per pending wash date from an immutable calendar slice."""
from psycopg.types.json import Jsonb

from core.errors import DomainError
from core.jobs import enqueue
from domain.calendars import stop
from domain.demand_series import snapshot
from domain.holt import workload

KIND = "forecast_wash_arrivals"
DETAIL = """
    SELECT e.*, j.status AS job_status, j.error
    FROM wash_estimates e JOIN jobs j ON j.id=e.job_id
"""


def request_forecast(conn, stop_id, target_on):
    registered_stop = stop(conn, stop_id, lock=True)
    existing = conn.execute(DETAIL + "WHERE e.stop_id=%s AND e.target_on=%s", (stop_id, target_on)).fetchone()
    if existing is not None and existing["job_status"] != "failed":
        return existing
    history = snapshot(conn, registered_stop, target_on)
    job = enqueue(conn, KIND, {"stop_id": stop_id, "target_on": target_on.isoformat()})
    conn.execute(
        """
        INSERT INTO wash_estimates(stop_id,target_on,job_id,history) VALUES (%s,%s,%s,%s)
        ON CONFLICT (stop_id,target_on) DO UPDATE SET job_id=excluded.job_id, history=excluded.history
        """,
        (stop_id, target_on, job["id"], Jsonb(history)),
    )
    return conn.execute(DETAIL + "WHERE e.job_id=%s", (job["id"],)).fetchone()


def finish_forecast(conn, stop_id, target_on):
    existing = conn.execute(
        "SELECT id,history FROM wash_estimates WHERE stop_id=%s AND target_on=%s FOR UPDATE",
        (stop_id, target_on),
    ).fetchone()
    result = workload(existing["history"])
    conn.execute("UPDATE wash_estimates SET result=%s WHERE id=%s", (Jsonb(result), existing["id"]))
    return {"estimate_id": existing["id"], "workload": result}


def estimate(conn, estimate_id):
    row = conn.execute(DETAIL + "WHERE e.id=%s", (estimate_id,)).fetchone()
    if row is None:
        raise DomainError(404, "Wash estimate not found")
    return row


def estimates(conn, stop_id):
    stop(conn, stop_id)
    return conn.execute(
        """SELECT e.id,e.target_on,e.result,j.status AS job_status FROM wash_estimates e
           JOIN jobs j ON j.id=e.job_id WHERE e.stop_id=%s ORDER BY e.target_on DESC""",
        (stop_id,),
    ).fetchall()
