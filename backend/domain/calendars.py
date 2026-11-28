"""Track planned stop days separately from observed inbound counts."""
from core.errors import DomainError


def stop(conn, stop_id, *, lock=False):
    clause = " FOR UPDATE" if lock else ""
    row = conn.execute("SELECT * FROM tour_stops WHERE id=%s" + clause, (stop_id,)).fetchone()
    if row is None:
        raise DomainError(404, "Tour stop not found")
    return row


def list_stops(conn, limit, offset):
    return conn.execute(
        "SELECT * FROM tour_stops ORDER BY starts_on DESC, stop_code LIMIT %s OFFSET %s",
        (limit, offset),
    ).fetchall()


def add_stop(conn, form, *, seed=False):
    conflict = " ON CONFLICT(stop_code) DO NOTHING" if seed else ""
    row = conn.execute(
        """
        INSERT INTO tour_stops(stop_code,venue,starts_on,ends_on)
        VALUES (%(stop_code)s,%(venue)s,%(starts_on)s,%(ends_on)s)
        """ + conflict + " RETURNING *",
        form.model_dump(),
    ).fetchone()
    return row or conn.execute("SELECT * FROM tour_stops WHERE stop_code=%s", (form.stop_code,)).fetchone()


def add_day(conn, stop_id, work_on, form, *, seed=False, received=None):
    calendar = stop(conn, stop_id, lock=True)
    if not calendar["starts_on"] <= work_on <= calendar["ends_on"]:
        raise DomainError(409, "Wash day falls outside the tour stop")
    conflict = " ON CONFLICT(stop_id,work_on) DO NOTHING" if seed else ""
    return conn.execute(
        """
        INSERT INTO wash_days(stop_id,work_on,is_open,closure_note,received_sleeves)
        VALUES (%s,%s,%s,%s,%s)
        """ + conflict + " RETURNING *",
        (stop_id, work_on, form.is_open, form.closure_note, received),
    ).fetchone()


def day(conn, stop_id, work_on):
    result = conn.execute("SELECT * FROM wash_days WHERE stop_id=%s AND work_on=%s", (stop_id, work_on)).fetchone()
    if result is None:
        raise DomainError(409, f"Wash calendar has no entry for {work_on.isoformat()}")
    return result


def count_arrivals(conn, stop_id, work_on, form):
    stop(conn, stop_id, lock=True)
    registered = day(conn, stop_id, work_on)
    if not registered["is_open"]:
        raise DomainError(409, "A scheduled closure cannot receive laundry counts")
    if registered["received_sleeves"] is not None:
        if registered["received_sleeves"] == form.received_sleeves:
            return registered
        raise DomainError(409, "An observed count has already been recorded")
    return conn.execute(
        "UPDATE wash_days SET received_sleeves=%s WHERE stop_id=%s AND work_on=%s RETURNING *",
        (form.received_sleeves, stop_id, work_on),
    ).fetchone()


def list_days(conn, stop_id):
    stop(conn, stop_id)
    return conn.execute("SELECT * FROM wash_days WHERE stop_id=%s ORDER BY work_on", (stop_id,)).fetchall()
