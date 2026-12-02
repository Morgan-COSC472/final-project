import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from store import MetricStore


@pytest.fixture()
def client():
    app = create_app(MetricStore())
    app.config["TESTING"] = True
    return app.test_client()


def post(client, payload):
    return client.post("/metrics", json=payload)


def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.get_json() == {"status": "ok"}


def test_post_metric_returns_201_and_echoes_record(client):
    payload = {
        "modelId": "sentiment-clf",
        "versionId": "v2",
        "name": "accuracy",
        "value": 0.91,
        "timestamp": "2026-11-20T10:00:00Z",
    }
    res = post(client, payload)
    assert res.status_code == 201
    body = res.get_json()
    assert body["modelId"] == "sentiment-clf"
    assert body["versionId"] == "v2"
    assert body["name"] == "accuracy"
    assert body["value"] == 0.91
    assert body["timestamp"] == "2026-11-20T10:00:00Z"


def test_post_metric_defaults_timestamp_to_now(client):
    res = post(client, {"modelId": "m", "versionId": "v1", "name": "latency_ms", "value": 42})
    assert res.status_code == 201
    ts = res.get_json()["timestamp"]
    parsed = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    assert parsed.tzinfo is not None
    assert abs((datetime.now(timezone.utc) - parsed).total_seconds()) < 60


@pytest.mark.parametrize("payload", [
    {"versionId": "v1", "name": "accuracy", "value": 1},
    {"modelId": "m", "name": "accuracy", "value": 1},
    {"modelId": "m", "versionId": "v1", "value": 1},
    {"modelId": "m", "versionId": "v1", "name": "accuracy"},
    {"modelId": "m", "versionId": "v1", "name": "accuracy", "value": "high"},
    {"modelId": "m", "versionId": "v1", "name": "accuracy", "value": True},
])
def test_post_metric_rejects_malformed_payloads(client, payload):
    res = post(client, payload)
    assert res.status_code == 400
    assert res.get_json()["error"]["code"] == "bad_request"


def test_post_metric_rejects_bad_timestamp(client):
    res = post(client, {
        "modelId": "m", "versionId": "v1", "name": "accuracy",
        "value": 0.9, "timestamp": "not-a-date",
    })
    assert res.status_code == 400
    assert "timestamp" in res.get_json()["error"]["message"]


def test_post_metric_rejects_non_json_body(client):
    res = client.post("/metrics", data="hello", content_type="text/plain")
    assert res.status_code == 400
    assert res.get_json()["error"]["code"] == "bad_request"


def test_get_metrics_buckets_by_hour_with_mean_and_count(client):
    base = datetime(2026, 11, 20, 10, 0, tzinfo=timezone.utc)
    for minutes, value in [(5, 0.90), (25, 0.92), (55, 0.94)]:
        ts = (base + timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")
        assert post(client, {"modelId": "m", "versionId": "v1", "name": "accuracy", "value": value, "timestamp": ts}).status_code == 201
    ts_next_hour = (base + timedelta(hours=1, minutes=5)).isoformat().replace("+00:00", "Z")
    assert post(client, {"modelId": "m", "versionId": "v1", "name": "accuracy", "value": 1.0, "timestamp": ts_next_hour}).status_code == 201

    res = client.get("/models/m/metrics?versionId=v1&name=accuracy")
    assert res.status_code == 200
    buckets = res.get_json()["buckets"]
    assert len(buckets) == 2
    first, second = buckets
    assert first["timestamp"] == "2026-11-20T10:00:00Z"
    assert first["count"] == 3
    assert first["mean"] == pytest.approx((0.90 + 0.92 + 0.94) / 3)
    assert second["timestamp"] == "2026-11-20T11:00:00Z"
    assert second["count"] == 1
    assert second["mean"] == 1.0


def test_get_metrics_filters_by_version_name_and_window(client):
    base = datetime(2026, 11, 20, 10, 0, tzinfo=timezone.utc)
    rows = [
        ("v1", "accuracy", 0.9, 0), ("v2", "accuracy", 0.95, 0),
        ("v1", "latency_ms", 50, 0), ("v1", "accuracy", 0.88, 120),
    ]
    for version, name, value, offset_min in rows:
        ts = (base + timedelta(minutes=offset_min)).isoformat().replace("+00:00", "Z")
        post(client, {"modelId": "m", "versionId": version, "name": name, "value": value, "timestamp": ts})

    res = client.get("/models/m/metrics?versionId=v1&name=accuracy")
    buckets = res.get_json()["buckets"]
    assert {b["name"] for b in buckets} == {"accuracy"}
    assert sum(b["count"] for b in buckets) == 2

    res = client.get("/models/m/metrics?versionId=v1&from=2026-11-20T11:00:00Z")
    buckets = res.get_json()["buckets"]
    assert sum(b["count"] for b in buckets) == 1

    res = client.get("/models/m/metrics?name=latency_ms")
    buckets = res.get_json()["buckets"]
    assert len(buckets) == 1 and buckets[0]["count"] == 1


def test_get_metrics_custom_bucket_size(client):
    base = datetime(2026, 11, 20, 10, 0, tzinfo=timezone.utc)
    for minutes in (0, 10, 20, 40):
        ts = (base + timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")
        post(client, {"modelId": "m", "versionId": "v1", "name": "accuracy", "value": 1, "timestamp": ts})

    res = client.get("/models/m/metrics?bucket=600")
    buckets = res.get_json()["buckets"]
    assert [b["timestamp"] for b in buckets] == [
        "2026-11-20T10:00:00Z", "2026-11-20T10:10:00Z", "2026-11-20T10:20:00Z", "2026-11-20T10:40:00Z",
    ]


def test_get_metrics_empty_for_unknown_model_returns_empty_buckets(client):
    res = client.get("/models/nope/metrics")
    assert res.status_code == 200
    assert res.get_json() == {"buckets": []}


@pytest.mark.parametrize("query", ["bucket=0", "bucket=-5", "bucket=abc", "from=banana", "from=2026-11-21T00:00:00Z&to=2026-11-20T00:00:00Z"])
def test_get_metrics_rejects_bad_query_params(client, query):
    res = client.get(f"/models/m/metrics?{query}")
    assert res.status_code == 400
    assert res.get_json()["error"]["code"] == "bad_request"


def test_unknown_route_uses_shared_error_shape(client):
    res = client.get("/nope")
    assert res.status_code == 404
    assert set(res.get_json()["error"].keys()) == {"code", "message"}


def test_demo_fixtures_have_expected_shape():
    from fixtures import demo_metrics
    points = demo_metrics()
    assert points, "fixtures must not be empty"
    for p in points:
        assert p["modelId"] == "sentiment-clf"
        assert p["versionId"] in {"v1", "v2"}
        assert p["name"] in {"accuracy", "latency_ms"}
        assert isinstance(p["value"], (int, float))
    assert {p["versionId"] for p in points} == {"v1", "v2"}
    assert {p["name"] for p in points} == {"accuracy", "latency_ms"}


def test_metrics_survive_restart(tmp_path):
    database = tmp_path / 'metrics.sqlite3'
    first = create_app(MetricStore(database)).test_client()
    post(first, {'modelId': 'm', 'versionId': 'real-uuid', 'name': 'accuracy', 'value': 0.9})
    second = create_app(MetricStore(database)).test_client()
    assert second.get('/models/m/metrics?versionId=real-uuid').json['buckets'][0]['mean'] == 0.9


@pytest.mark.parametrize('value', [float('nan'), float('inf'), 10**400])
def test_non_finite_metrics_are_rejected(client, value):
    assert post(client, {'modelId': 'm', 'versionId': 'v', 'name': 'accuracy', 'value': value}).status_code == 400
