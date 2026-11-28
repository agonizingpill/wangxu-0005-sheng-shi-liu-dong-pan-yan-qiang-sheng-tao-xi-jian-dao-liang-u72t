"""The Cixi stop leaves one damaged calendar page for the clerk to re-enter."""
from datetime import date

from domain.contracts import Station, Stop, WashDay

CIXI = Stop(stop_code="CX-HARBOR-NOV", venue="慈溪东港青少年体育节",
            starts_on=date(2026, 11, 1), ends_on=date(2026, 11, 20))
STATIONS = (
    Station(station_code="BLUE-RACK", sleeve_batch_size=8, minutes_per_batch=26, shift_minutes=114),
    Station(station_code="GREEN-RACK", sleeve_batch_size=6, minutes_per_batch=23, shift_minutes=146),
)
COUNT_BY_DAY = {1: 0, 2: 24, 3: 29, 5: 28, 6: 35, 7: 32, 9: 39, 10: 34, 12: 38,
                13: 43, 14: 38, 16: 40, 17: 45}
CLOSURES = {4: "墙体转场，关洗检窗口", 15: "体育馆例行闭馆"}


def register_days():
    for day in range(1, 21):
        if day == 8:
            continue
        reason = CLOSURES.get(day)
        yield date(2026, 11, day), WashDay(is_open=reason is None, closure_note=reason), COUNT_BY_DAY.get(day)
