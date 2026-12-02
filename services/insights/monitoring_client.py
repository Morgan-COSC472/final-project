import json
import os
import urllib.error
import urllib.request
from urllib.parse import urlencode, quote

DEFAULT_MONITORING_URL = "http://localhost:5002"
TIMEOUT_SECONDS = 10


class MonitoringUnavailable(Exception):
    pass


def fetch_buckets(model_id, *, version_id=None, name=None, base_url=None, timeout=TIMEOUT_SECONDS):
    base_url = (base_url or os.environ.get("MONITORING_URL") or DEFAULT_MONITORING_URL).rstrip("/")
    query = urlencode({k: v for k, v in {"versionId": version_id, "name": name}.items() if v})
    url = f"{base_url}/models/{quote(model_id, safe='')}/metrics" + (f"?{query}" if query else "")
    try:
        with urllib.request.urlopen(url, timeout=timeout) as res:
            body = json.loads(res.read().decode())
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
        raise MonitoringUnavailable(f"monitoring service unreachable: {e}") from e
    if not isinstance(body, dict) or not isinstance(body.get('buckets'), list):
        raise MonitoringUnavailable('monitoring returned an invalid response')
    return body['buckets']


def summarize(buckets):
    by_name = {}
    for b in buckets:
        by_name.setdefault(b["name"], []).append(b)
    summaries = []
    for name, items in sorted(by_name.items()):
        items.sort(key=lambda b: b["timestamp"])
        means = [b["mean"] for b in items]
        summaries.append({
            "metric": name,
            "points": len(items),
            "window": f"{items[0]['timestamp']} to {items[-1]['timestamp']}",
            "firstMean": means[0],
            "lastMean": means[-1],
            "delta": round(means[-1] - means[0], 6),
            "mean": round(sum(means) / len(means), 6),
            "totalCount": sum(b["count"] for b in items),
        })
    return summaries
