"""Transparent one-bucket trend extrapolation; not a validated causal forecast."""
import math
from datetime import datetime, timedelta, timezone
from statistics import median

MIN_BUCKETS = 6
MAX_BUCKETS = 24
RATE_METRICS = {'accuracy', 'precision', 'recall', 'f1', 'f1_score', 'roc_auc'}


def forecast(buckets):
    groups = {}
    for bucket in buckets:
        groups.setdefault(bucket['name'], []).append(bucket)
    results = []
    for name, items in sorted(groups.items()):
        items = sorted(items, key=lambda b: datetime.fromisoformat(b['timestamp'].replace('Z', '+00:00')))[-MAX_BUCKETS:]
        if len(items) < MIN_BUCKETS:
            continue
        times = [datetime.fromisoformat(b['timestamp'].replace('Z', '+00:00')) for b in items]
        intervals = [(b-a).total_seconds() for a, b in zip(times, times[1:])]
        if any(interval <= 0 for interval in intervals):
            continue
        horizon = median(intervals)
        x = [(t-times[0]).total_seconds()/3600 for t in times]
        y = [b['mean'] for b in items]
        try:
            xm, ym = sum(x)/len(x), sum(y)/len(y)
            denominator = sum((v-xm)**2 for v in x)
            slope = sum((a-xm)*(b-ym) for a, b in zip(x, y))/denominator
            intercept = ym-slope*xm
            predicted = intercept+slope*(x[-1]+horizon/3600)
            residual = math.sqrt(sum((b-(intercept+slope*a))**2 for a, b in zip(x, y))/(len(x)-2))
            if not all(math.isfinite(v) for v in [predicted, residual, slope]):
                continue
        except (ArithmeticError, ValueError):
            continue
        if name in RATE_METRICS:
            predicted = min(1, max(0, predicted))
        elif name == 'latency_ms':
            predicted = max(0, predicted)
        results.append({
            'metric': name,
            'predictedMean': round(predicted, 6),
            'forecastTimestamp': (times[-1]+timedelta(seconds=horizon)).astimezone(timezone.utc).isoformat().replace('+00:00', 'Z'),
            'horizonSeconds': horizon,
            'observations': len(items),
            'slopePerHour': round(slope, 6),
            'residualStdDev': round(residual, 6),
            'method': 'Least-squares linear trend over the latest 6–24 time buckets',
            'limitations': 'Exploratory extrapolation, not backtested. Residual variation is not a confidence interval. Gaps, drift, and nonlinear trends can invalidate it.',
        })
    return results
