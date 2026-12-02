from datetime import datetime, timedelta, timezone

import pytest

from forecasting import forecast
from monitoring_client import summarize


def points(values, name='accuracy', step_hours=1):
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return [{'name': name, 'timestamp': (start+timedelta(hours=i*step_hours)).isoformat().replace('+00:00', 'Z'),
             'mean': value, 'count': 10} for i, value in enumerate(values)]


def test_linear_forecast_has_known_answer_and_time():
    result = forecast(points([.9-.01*i for i in range(8)]))[0]
    assert result['predictedMean'] == pytest.approx(.82)
    assert result['forecastTimestamp'] == '2026-01-01T08:00:00Z'
    assert result['slopePerHour'] == -.01
    assert result['residualStdDev'] == 0
    assert result['observations'] == 8


def test_sparse_history_does_not_invent_forecast():
    assert forecast(points([.9]*5)) == []


def test_elapsed_time_and_metric_bounds():
    result = forecast(points([0, .2, .4, .6, .8, 1], step_hours=2))[0]
    assert result['predictedMean'] == 1
    assert result['horizonSeconds'] == 7200
    assert result['slopePerHour'] == .1
    assert forecast(points([5, 4, 3, 2, 1, 0], 'latency_ms'))[0]['predictedMean'] == 0


def test_forecast_uses_recent_window_and_separate_metrics():
    result = forecast(points([100]*6+[.8]*24)+points([12]*8, 'latency_ms'))
    assert {p['metric'] for p in result} == {'accuracy', 'latency_ms'}
    assert result[0]['observations'] == 24
    assert result[0]['predictedMean'] == .8


def test_summary_weights_by_measurement_count():
    buckets = points([1, 0])
    buckets[0]['count'], buckets[1]['count'] = 1, 3
    assert summarize(buckets)[0]['mean'] == .25
