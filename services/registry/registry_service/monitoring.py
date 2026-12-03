"""Best-effort telemetry. A monitoring outage must not break model serving."""
import json
from urllib.request import Request, urlopen


def record_latency(base_url, model_id, version_id, elapsed_ms, timestamp):
    if not base_url:
        return
    payload = dict(modelId=model_id, versionId=version_id, name='latency_ms',
                   value=elapsed_ms, timestamp=timestamp)
    request = Request(base_url.rstrip('/') + '/metrics', data=json.dumps(payload).encode(),
                      headers={'Content-Type': 'application/json'})
    with urlopen(request, timeout=1) as response:
        if response.status != 201:
            raise RuntimeError('Monitoring rejected latency measurement')


def record_metric(base_url, model_id, version_id, name, value, timestamp):
    """Post one score (such as a new version's test accuracy). Best effort, like latency."""
    if not base_url:
        return
    payload = dict(modelId=model_id, versionId=version_id, name=name, value=value, timestamp=timestamp)
    request = Request(base_url.rstrip('/') + '/metrics', data=json.dumps(payload).encode(),
                      headers={'Content-Type': 'application/json'})
    with urlopen(request, timeout=2) as response:
        if response.status != 201:
            raise RuntimeError('Monitoring rejected the metric')
