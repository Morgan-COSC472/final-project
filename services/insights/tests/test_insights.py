import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import monitoring_client
import openai_client
from app import create_app

BUCKETS = [
    {"name": "accuracy", "timestamp": "2026-11-20T00:00:00Z", "mean": 0.906, "count": 60},
    {"name": "accuracy", "timestamp": "2026-11-20T01:00:00Z", "mean": 0.893, "count": 62},
    {"name": "latency_ms", "timestamp": "2026-11-20T00:00:00Z", "mean": 55.0, "count": 60},
    {"name": "latency_ms", "timestamp": "2026-11-20T01:00:00Z", "mean": 54.5, "count": 58},
]

GOOD_OPENAI_RESULT = {
    "answer": "Accuracy drifted down ~1.4% while latency is stable, pointing to input drift.",
    "evidence": [{"metric": "accuracy", "versionId": "v2", "window": "last 2h", "detail": "mean fell from 0.906 to 0.893"}],
    "recommendations": ["Retrain on recent labeled data and register a new version."],
}


def make_client(ask_json=None, fetch_buckets=None):
    app = create_app(
        ask_json=ask_json or (lambda system, user: GOOD_OPENAI_RESULT),
        fetch_buckets=fetch_buckets or (lambda model_id, version_id=None: BUCKETS),
    )
    app.config["TESTING"] = True
    return app.test_client()


def ask(client, payload=None):
    return client.post("/insights", json=payload or {"modelId": "sentiment-clf", "versionId": "v2", "question": "Why is accuracy changing?"})


def test_health(client=None):
    c = make_client()
    res = c.get("/health")
    assert res.status_code == 200
    assert res.get_json() == {"status": "ok"}


@pytest.mark.parametrize("payload", [
    {"versionId": "v2", "question": "q"},
    {"modelId": "m", "question": "q"},
    {"modelId": "m", "versionId": "v2"},
    {"modelId": "m", "versionId": "v2", "question": "   "},
])
def test_missing_fields_return_400(payload):
    res = ask(make_client(), payload)
    assert res.status_code == 400
    assert res.get_json()["error"]["code"] == "bad_request"


def test_non_json_body_returns_400():
    c = make_client()
    res = c.post("/insights", data="hello", content_type="text/plain")
    assert res.status_code == 400
    assert res.get_json()["error"]["code"] == "bad_request"


def test_happy_path_returns_answer_evidence_recommendations():
    captured = {}

    def fake_ask(system, user):
        captured["system"] = system
        captured["user"] = user
        return GOOD_OPENAI_RESULT

    res = ask(make_client(ask_json=fake_ask))
    assert res.status_code == 200
    body = res.get_json()
    assert body["answer"].startswith("Accuracy drifted")
    assert body["evidence"][0]["metric"] == "accuracy"
    assert body["recommendations"] == ["Retrain on recent labeled data and register a new version."]
    assert "sentiment-clf" in captured["user"]
    assert "Why is accuracy changing?" in captured["user"]
    assert "accuracy" in captured["user"] and "0.906" in captured["user"]


def test_insufficient_history_returns_200_without_calling_openai():
    called = []

    def fake_ask(system, user):
        called.append(True)
        return GOOD_OPENAI_RESULT

    res = ask(make_client(ask_json=fake_ask, fetch_buckets=lambda model_id, version_id=None: []))
    assert res.status_code == 200
    body = res.get_json()
    assert "Not enough historical metrics" in body["answer"]
    assert body["evidence"] == []
    assert body["recommendations"] == []
    assert called == []


def test_openai_failure_returns_503():
    def failing_ask(system, user):
        raise openai_client.OpenAIError("boom")

    res = ask(make_client(ask_json=failing_ask))
    assert res.status_code == 503
    assert res.get_json()["error"]["code"] == "upstream_unavailable"


def test_monitoring_down_returns_503():
    def down(model_id, version_id=None):
        raise monitoring_client.MonitoringUnavailable("connection refused")

    res = ask(make_client(fetch_buckets=down))
    assert res.status_code == 503
    assert res.get_json()["error"]["code"] == "upstream_unavailable"


def test_malformed_openai_result_returns_503():
    res = ask(make_client(ask_json=lambda system, user: {"unexpected": True}))
    assert res.status_code == 503
    assert res.get_json()["error"]["code"] == "upstream_unavailable"


def test_evidence_and_recommendations_are_coerced_to_lists():
    weird = {"answer": "ok", "evidence": "none", "recommendations": None}
    res = ask(make_client(ask_json=lambda system, user: weird))
    assert res.status_code == 200
    body = res.get_json()
    assert body["evidence"] == []
    assert body["recommendations"] == []


def test_unknown_route_uses_shared_error_shape():
    res = make_client().get("/nope")
    assert res.status_code == 404
    assert set(res.get_json()["error"].keys()) == {"code", "message"}


def test_model_context_and_forecast_reach_openai():
    from test_forecasting import points
    captured = {}
    def ask_json(system, user):
        captured.update(system=system, user=user)
        return GOOD_OPENAI_RESULT
    context = {'algorithm': 'SVM', 'hyperparameters': {'C': 1.0, 'kernel': 'rbf'},
               'errors': ['Expected 5 input features, received 4'], 'datasetInfo': 'Five numeric features'}
    c = make_client(ask_json=ask_json, fetch_buckets=lambda *args, **kwargs: points([.9-.01*i for i in range(8)]))
    res = c.post('/insights', json={'modelId': 'm', 'versionId': 'v', 'question': 'How should I tune C and fix the feature error?', 'modelContext': context})
    assert res.status_code == 200
    assert res.json['forecasts'][0]['predictedMean'] == .82
    assert 'SVM' in captured['user'] and 'Expected 5 input features' in captured['user']
    assert '0.82' in captured['user'] and 'validation metrics' in captured['system']


@pytest.mark.parametrize('context', [[], {'unknown': 'field'}, {'algorithm': 1},
    {'hyperparameters': {'C': float('nan')}}, {'hyperparameters': {'C': {'nested': 1}}},
    {'errors': 'not a list'}, {'errors': ['x'*2001]}, {'datasetInfo': 'x'*2001}])
def test_invalid_context_rejected_before_provider_request(context):
    res = make_client().post('/insights', json={'modelId': 'm', 'versionId': 'v', 'question': 'q', 'modelContext': context})
    assert res.status_code == 400


def test_malformed_evidence_returns_provider_error():
    res = ask(make_client(ask_json=lambda *args: {'answer': 'ok', 'evidence': [None]}))
    assert res.status_code == 503


def test_demo_forecasts_are_labeled_and_do_not_call_openai(monkeypatch):
    from test_forecasting import points
    monkeypatch.setenv('INSIGHTS_MODE', 'demo')
    def should_not_call(*args):
        raise AssertionError('Demo must not call OpenAI')
    c = make_client(ask_json=should_not_call, fetch_buckets=lambda *args, **kwargs: points([.8]*6))
    res = ask(c)
    assert res.json['mode'] == 'demo'
    assert res.json['forecasts'][0]['predictedMean'] == .8
    assert 'no OpenAI request was made' in res.json['answer']


def test_error_debugging_works_without_metric_history():
    captured = []
    c = make_client(ask_json=lambda system, user: (captured.append(user) or GOOD_OPENAI_RESULT),
                    fetch_buckets=lambda *args, **kwargs: [])
    res = c.post('/insights', json={'modelId': 'm', 'versionId': 'v', 'question': 'Help debug this deployment error',
                                   'modelContext': {'errors': ['Missing scaler in exported pipeline']}})
    assert res.status_code == 200
    assert res.json['forecasts'] == []
    assert 'Missing scaler' in captured[0]
