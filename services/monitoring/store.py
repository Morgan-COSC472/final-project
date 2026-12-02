import math
import sqlite3
import threading
from pathlib import Path
from datetime import datetime, timezone

DEFAULT_BUCKET_SECONDS = 3600


def parse_timestamp(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("timestamp must be a non-empty ISO 8601 string")
    text = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError(f"invalid ISO 8601 timestamp: {value!r}")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def iso(dt):
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class MetricStore:
    def __init__(self, database=None):
        self._points = []
        self._lock = threading.Lock()
        self.database = Path(database) if database else None
        if self.database:
            self.database.parent.mkdir(parents=True, exist_ok=True)
            with sqlite3.connect(self.database) as db:
                db.execute('CREATE TABLE IF NOT EXISTS metrics (modelId TEXT, versionId TEXT, name TEXT, value REAL, timestamp TEXT)')
                db.execute('CREATE INDEX IF NOT EXISTS metrics_lookup ON metrics(modelId, versionId, name, timestamp)')

    def add(self, model_id, version_id, name, value, timestamp):
        record = {
            "modelId": model_id,
            "versionId": version_id,
            "name": name,
            "value": float(value),
            "timestamp": iso(timestamp),
        }
        if self.database:
            with sqlite3.connect(self.database, timeout=30) as db:
                db.execute('INSERT INTO metrics VALUES (?,?,?,?,?)', tuple(record.values()))
        else:
            with self._lock:
                self._points.append({**record, "_ts": timestamp})
        return record

    def query(self, model_id, version_id=None, name=None, start=None, end=None, bucket_seconds=DEFAULT_BUCKET_SECONDS):
        if self.database:
            with sqlite3.connect(self.database, timeout=30) as db:
                db.row_factory = sqlite3.Row
                points = [dict(row) for row in db.execute('SELECT * FROM metrics WHERE modelId=?', (model_id,))]
            points = [{**p, '_ts': parse_timestamp(p['timestamp'])} for p in points]
        else:
            with self._lock:
                points = [p for p in self._points if p['modelId'] == model_id]
        if version_id is not None:
            points = [p for p in points if p["versionId"] == version_id]
        if name is not None:
            points = [p for p in points if p["name"] == name]
        if start is not None:
            points = [p for p in points if p["_ts"] >= start]
        if end is not None:
            points = [p for p in points if p["_ts"] < end]

        buckets = {}
        for p in points:
            bucket_start = math.floor(p["_ts"].timestamp() / bucket_seconds) * bucket_seconds
            key = (p["name"], bucket_start)
            buckets.setdefault(key, []).append(p["value"])

        out = []
        for (metric_name, bucket_start), values in buckets.items():
            out.append({
                "name": metric_name,
                "timestamp": iso(datetime.fromtimestamp(bucket_start, tz=timezone.utc)),
                "mean": sum(values) / len(values),
                "count": len(values),
            })
        out.sort(key=lambda b: (b["timestamp"], b["name"]))
        return {"buckets": out}
