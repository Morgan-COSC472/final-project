import math
from datetime import datetime, timedelta, timezone

MODEL_ID = "sentiment-clf"

BASE = {"accuracy": {"v1": 0.884, "v2": 0.906}, "latency_ms": {"v1": 48.0, "v2": 55.0}}


def demo_metrics(model_id=MODEL_ID, hours=24, points_per_hour=5, version_ids=None):
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    points = []
    for name, per_version in BASE.items():
        for version_id, base in per_version.items():
            for i in range(hours * points_per_hour):
                ts = now - timedelta(minutes=(hours * points_per_hour - 1 - i) * (60 // points_per_hour))
                if name == "accuracy":
                    value = base + math.sin(i / 3) * 0.012 - (i / (hours * points_per_hour)) * 0.013
                    value = round(value, 4)
                else:
                    value = round(base + math.sin(i / 2) * 6 + ((i * 7) % 5), 1)
                points.append({
                    "modelId": model_id,
                    "versionId": dict(zip(["v1", "v2"], version_ids or ["v1", "v2"]))[version_id],
                    "name": name,
                    "value": value,
                    "timestamp": ts.isoformat().replace("+00:00", "Z"),
                })
    points.sort(key=lambda p: p["timestamp"])
    return points
