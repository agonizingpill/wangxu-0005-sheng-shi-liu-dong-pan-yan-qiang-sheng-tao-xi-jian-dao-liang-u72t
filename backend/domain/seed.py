"""Populate stops, operating days and station throughput without replacing edits."""
from domain.calendars import add_day, add_stop
from domain.stations import add_station
from domain.tour_fixtures import CIXI, STATIONS, register_days


def seed(conn):
    stop_id = add_stop(conn, CIXI, seed=True)["id"]
    for work_on, form, received in register_days():
        add_day(conn, stop_id, work_on, form, seed=True, received=received)
    for station in STATIONS:
        add_station(conn, stop_id, station, seed=True)
