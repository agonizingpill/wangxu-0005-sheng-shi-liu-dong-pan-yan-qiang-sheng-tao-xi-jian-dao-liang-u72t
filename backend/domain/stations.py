"""Station registry with capacities measured in completed basket batches."""
from core.errors import DomainError
from domain.calendars import stop

FIELDS = """
    id,stop_id,station_code,sleeve_batch_size,minutes_per_batch,shift_minutes,
    (shift_minutes / minutes_per_batch) * sleeve_batch_size AS sleeve_capacity
"""


def add_station(conn, stop_id, form, *, seed=False):
    stop(conn, stop_id)
    conflict = " ON CONFLICT(stop_id,station_code) DO NOTHING" if seed else ""
    return conn.execute(
        """
        INSERT INTO wash_stations(stop_id,station_code,sleeve_batch_size,minutes_per_batch,shift_minutes)
        VALUES (%(stop_id)s,%(station_code)s,%(sleeve_batch_size)s,%(minutes_per_batch)s,%(shift_minutes)s)
        """ + conflict + " RETURNING " + FIELDS,
        {"stop_id": stop_id, **form.model_dump()},
    ).fetchone()


def station(conn, stop_id, station_id):
    row = conn.execute(
        "SELECT " + FIELDS + " FROM wash_stations WHERE stop_id=%s AND id=%s", (stop_id, station_id)
    ).fetchone()
    if row is None:
        raise DomainError(404, "Station is not assigned to this tour stop")
    return row


def stations(conn, stop_id):
    stop(conn, stop_id)
    return conn.execute(
        "SELECT " + FIELDS + " FROM wash_stations WHERE stop_id=%s ORDER BY station_code", (stop_id,)
    ).fetchall()
