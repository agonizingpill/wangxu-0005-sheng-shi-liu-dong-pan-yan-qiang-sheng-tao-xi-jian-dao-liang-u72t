"""Queue one calculation per pending wash date from an immutable calendar slice."""
from psycopg.types.json import Jsonb

from core.errors import DomainError
from core.jobs import enqueue
from domain.calendars import stop
from domain.demand_series import sample_epoch, snapshot
from domain.holt import workload

KIND = "forecast_wash_arrivals"

# A forecast is usable only when its calculation finished, its sample matches the
# newest ledger state before the target day, and the target day has no intake yet.
AVAILABLE = """
    j.status = 'succeeded'
    AND e.result IS NOT NULL
    AND e.sample_revision = (
        SELECT coalesce(max(d.revision), 0) FROM wash_days d
        WHERE d.stop_id = e.stop_id AND d.work_on < e.target_on
    )
    AND a.is_open
    AND a.received_sleeves IS NULL
"""
DETAIL = """
    SELECT e.*, j.status AS job_status, j.error, (""" + AVAILABLE + """) AS available
    FROM wash_estimates e
    JOIN jobs j ON j.id = e.job_id
    JOIN wash_days a ON a.stop_id = e.stop_id AND a.work_on = e.target_on
"""


def detail(conn, estimate_id):
    row = conn.execute(DETAIL + "WHERE e.id=%s", (estimate_id,)).fetchone()
    if row is None:
        raise DomainError(404, "Wash estimate not found")
    return row


def latest_revision(conn, stop_id, target_on):
    return conn.execute(
        "SELECT coalesce(max(sample_revision), 0) AS revision FROM wash_estimates "
        "WHERE stop_id=%s AND target_on=%s",
        (stop_id, target_on),
    ).fetchone()["revision"]


def ensure(conn, stop_id, target_on, revision):
    """Make sure the revision for this sample exists and is being calculated.

    A revision already queued or calculated is returned untouched (so retries
    dispatch no work); a failed one is retried with a fresh job.
    """
    existing = conn.execute(
        """SELECT e.id, j.status AS job_status FROM wash_estimates e
           JOIN jobs j ON j.id=e.job_id
           WHERE e.stop_id=%s AND e.target_on=%s AND e.sample_revision=%s""",
        (stop_id, target_on, revision),
    ).fetchone()
    if existing is not None and existing["job_status"] != "failed":
        return detail(conn, existing["id"])
    history = snapshot(conn, stop(conn, stop_id), target_on)
    job = enqueue(conn, KIND, {
        "stop_id": stop_id, "target_on": target_on.isoformat(), "sample_revision": revision,
    })
    if existing is None:
        created = conn.execute(
            """
            INSERT INTO wash_estimates(stop_id,target_on,job_id,history,sample_revision)
            VALUES (%s,%s,%s,%s,%s) RETURNING id
            """,
            (stop_id, target_on, job["id"], Jsonb(history), revision),
        ).fetchone()
        return detail(conn, created["id"])
    conn.execute(
        "UPDATE wash_estimates SET job_id=%s, history=%s WHERE id=%s",
        (job["id"], Jsonb(history), existing["id"]),
    )
    return detail(conn, existing["id"])


def request_forecast(conn, stop_id, target_on):
    stop(conn, stop_id, lock=True)
    revision = sample_epoch(conn, stop_id, target_on)
    newest = conn.execute(
        """SELECT e.id, e.sample_revision, j.status AS job_status
           FROM wash_estimates e JOIN jobs j ON j.id=e.job_id
           WHERE e.stop_id=%s AND e.target_on=%s
           ORDER BY e.sample_revision DESC, e.id DESC LIMIT 1""",
        (stop_id, target_on),
    ).fetchone()
    if newest is not None and newest["sample_revision"] == revision and newest["job_status"] != "failed":
        return detail(conn, newest["id"])
    return ensure(conn, stop_id, target_on, revision)


def recalculate_stale(conn, stop_id, corrected_on):
    """Rebuild pending forecasts whose training sample now holds the correction.

    Only targets that already have a forecast are re-queued, a target that has
    recorded its intake keeps its history, and the newest revision is never
    replaced by an older sample.
    """
    pending = conn.execute(
        """
        SELECT DISTINCT e.target_on FROM wash_estimates e
        JOIN wash_days a ON a.stop_id=e.stop_id AND a.work_on=e.target_on
        WHERE e.stop_id=%s AND e.target_on>%s AND a.is_open AND a.received_sleeves IS NULL
        """,
        (stop_id, corrected_on),
    ).fetchall()
    queued = []
    for row in pending:
        revision = sample_epoch(conn, stop_id, row["target_on"])
        if latest_revision(conn, stop_id, row["target_on"]) >= revision:
            continue
        try:
            created = ensure(conn, stop_id, row["target_on"], revision)
        except DomainError:
            # The sample cannot be rebuilt yet; the day keeps its last forecast.
            continue
        queued.append(created["id"])
    return queued


def finish_forecast(conn, stop_id, target_on, sample_revision):
    stop(conn, stop_id, lock=True)
    existing = conn.execute(
        """SELECT id,sample_revision,history FROM wash_estimates
           WHERE stop_id=%s AND target_on=%s AND sample_revision=%s FOR UPDATE""",
        (stop_id, target_on, sample_revision),
    ).fetchone()
    if existing is None:
        raise DomainError(409, "This forecast revision is no longer recorded")
    if existing["sample_revision"] != sample_epoch(conn, stop_id, target_on):
        # An older job finishing late must not overwrite a newer revision.
        return {"estimate_id": existing["id"], "target_on": target_on, "superseded": True}
    result = workload(existing["history"])
    conn.execute(
        "UPDATE wash_estimates SET result=%s WHERE id=%s", (Jsonb(result), existing["id"])
    )
    return {"estimate_id": existing["id"], "workload": result}


def estimate(conn, estimate_id):
    return detail(conn, estimate_id)


def estimates(conn, stop_id):
    stop(conn, stop_id)
    return conn.execute(
        """SELECT e.id,e.target_on,e.result,e.sample_revision,e.created_at,e.history,
                  j.status AS job_status, (""" + AVAILABLE + """) AS available
           FROM wash_estimates e
           JOIN jobs j ON j.id = e.job_id
           JOIN wash_days a ON a.stop_id = e.stop_id AND a.work_on = e.target_on
           WHERE e.stop_id=%s ORDER BY e.target_on DESC, e.sample_revision DESC""",
        (stop_id,),
    ).fetchall()
