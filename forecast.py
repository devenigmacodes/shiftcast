"""Day-ahead forecasts and a chronological replay."""
import csv
import hashlib
import io
import math
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import mean, median
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "data/bike-sharing.zip"
EXPECTED_SHA = "b70182d0d0508e9abbb79306ce5c0cec34869000f8220175ac83d11dbe845401"
CAL_START = date(2012, 8, 1)
TEST_START = date(2012, 10, 1)
DAY = timedelta(days=1)


def load_days(path=ARCHIVE):
    if hashlib.sha256(path.read_bytes()).hexdigest() != EXPECTED_SHA:
        raise ValueError("UCI archive checksum mismatch.")
    counts = defaultdict(dict)
    workdays = {}
    with ZipFile(path) as archive, archive.open("hour.csv") as stream:
        for row in csv.DictReader(io.TextIOWrapper(stream, encoding="utf-8")):
            day = date.fromisoformat(row["dteday"])
            counts[day][int(row["hr"])] = int(row["cnt"])
            workdays[day] = int(row["workingday"])
    return counts, workdays


def replay_rows(counts, workdays):
    first_day = min(counts)
    for day in sorted(counts):
        week = day - 7 * DAY
        if week < first_day:
            continue
        for hour in range(24):
            actual = counts[day].get(hour)
            previous = [
                counts[prior][hour]
                for n in range(1, 29)
                if (prior := day - n * DAY) in counts
                and hour in counts[prior]
                and workdays[prior] == workdays[day]
            ]
            typical_count = median(previous) if previous else 0
            baseline = counts.get(week, {}).get(hour, typical_count)
            angle = 2 * math.pi * day.timetuple().tm_yday / 365.25
            typical = typical_count / 500
            features = (
                1, baseline / 500, typical, (mean(previous[:3]) if previous else typical_count) / 500,
                math.sin(angle), math.cos(angle), (day - first_day).days / 365,
                *(int(hour == h and workdays[day] == w)
                  for w in (0, 1) for h in range(24)),
            )
            yield day, hour, actual, baseline, features


def fit_ridge(rows, penalty=8):
    """Solve the regularized normal equations with partial pivoting."""
    width = len(rows[0][-1])
    matrix = [[0.0] * (width + 1) for _ in range(width)]
    for _, _, actual, _, features in rows:
        nonzero = [(i, x) for i, x in enumerate(features) if x]
        for i, x in nonzero:
            matrix[i][-1] += x * actual
            for j, y in nonzero:
                matrix[i][j] += x * y
    for i in range(1, width):
        matrix[i][i] += penalty
    for col in range(width):
        pivot = max(range(col, width), key=lambda i: abs(matrix[i][col]))
        matrix[col], matrix[pivot] = matrix[pivot], matrix[col]
        scale = matrix[col][col]
        matrix[col] = [value / scale for value in matrix[col]]
        for i in range(width):
            if i != col:
                factor = matrix[i][col]
                matrix[i] = [a - factor * b for a, b in zip(matrix[i], matrix[col])]
    return [row[-1] for row in matrix]


def predict(weights, features):
    return max(0, round(sum(weight * feature for weight, feature in zip(weights, features))))


def calibrate(rows, weights, coverage=0.90):
    errors = defaultdict(list)
    for _, hour, actual, _, features in rows:
        errors[hour // 6].append(abs(actual - predict(weights, features)))
    radii = {}
    for band, values in errors.items():
        rank = math.ceil((len(values) + 1) * coverage)
        radii[band] = sorted(values)[rank - 1]
    return radii


def build():
    counts, workdays = load_days()
    rows = list(replay_rows(counts, workdays))
    training = [row for row in rows if row[0] < CAL_START and row[2] is not None]
    calibration = [row for row in rows if CAL_START <= row[0] < TEST_START and row[2] is not None]
    test = [row for row in rows if row[0] >= TEST_START]
    weights = fit_ridge(training)
    radii = calibrate(calibration, weights)
    days = defaultdict(list)
    for day, hour, actual, baseline, features in test:
        forecast = predict(weights, features)
        radius = radii[hour // 6]
        days[day.isoformat()].append({
            "hour": hour, "actual": actual, "baseline": baseline, "forecast": forecast,
            "lower": max(0, forecast - radius), "upper": forecast + radius,
        })
    records = [row for day in days.values() for row in day if row["actual"] is not None]
    metrics = {
        "source_hours": sum(map(len, counts.values())),
        "train_hours": len(training), "calibration_hours": len(calibration),
        "test_hours": len(records), "test_days": len(days),
        "forecast_mae": mean(abs(r["forecast"] - r["actual"]) for r in records),
        "baseline_mae": mean(abs(r["baseline"] - r["actual"]) for r in records),
        "coverage": mean(r["lower"] <= r["actual"] <= r["upper"] for r in records),
        "interval_width": mean(r["upper"] - r["lower"] for r in records),
    }
    metrics["mae_reduction"] = 1 - metrics["forecast_mae"] / metrics["baseline_mae"]
    return {"metrics": metrics, "days": dict(days)}
