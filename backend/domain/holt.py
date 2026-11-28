"""Damped level and trend forecast selected with expanding one-step backtests."""
from itertools import product
from math import ceil
from statistics import mean


def one_step(observations, alpha, beta, damping):
    level = observations[1]
    trend = observations[1] - observations[0]
    for received in observations[2:]:
        previous_level = level
        level = alpha * received + (1 - alpha) * (level + damping * trend)
        trend = beta * (level - previous_level) + (1 - beta) * damping * trend
    return max(0.0, level + damping * trend)


def workload(history):
    open_days = [row for row in history if row["open"]]
    counts = [row["sleeves"] for row in open_days]
    validation = len(counts) - 3
    tuning_positions = range(6, validation)

    def tuning_error(params):
        return mean(abs(counts[i] - one_step(counts[:i], *params)) for i in tuning_positions)

    grid = product((0.25, 0.55, 0.8), (0.15, 0.35), (0.75, 0.9, 0.97))
    alpha, beta, damping = min(grid, key=tuning_error)
    selected = (alpha, beta, damping)
    tests = []
    for i in range(validation, len(counts)):
        prediction = one_step(counts[:i], *selected)
        tests.append({
            "date": open_days[i]["date"], "actual": counts[i],
            "forecast": round(prediction, 2), "residual": round(counts[i] - prediction, 2),
        })
    reserve = ceil(max(0.0, *(row["residual"] for row in tests)))
    prediction = one_step(counts, *selected)
    return {
        "algorithm": "Holt damped trend",
        "alpha": alpha, "beta": beta, "damping": damping,
        "history_open_days": len(counts), "history_closed_days": len(history) - len(counts),
        "rolling_tuning_mae": round(tuning_error(selected), 2),
        "recent_validation_mae": round(mean(abs(row["residual"]) for row in tests), 2),
        "validation": tests,
        "predicted_sleeves": round(prediction, 2),
        "reserve_sleeves": reserve,
        "recommended_sleeves": ceil(prediction) + reserve,
    }
